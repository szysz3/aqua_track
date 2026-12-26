#!/usr/bin/env bash
# AquaTrack Raspberry Pi Zero 2 W — Provisioning & Hardware Self-Test
#
# Idempotent single-command setup script to run directly on the Raspberry Pi Zero 2 W
# (or invoked automatically over SSH by `deploy_to_rpi.sh`).
#
# What it does:
#   1. Enables maintenance mode (`/tmp/aquatrack_maintenance`) so the Pi never auto-halts
#   2. Installs required apt packages (`python3-picamera2`, `i2c-tools`, `python3-smbus2`, etc.)
#   3. Installs UUGear Witty Pi 4 software into `~/wittypi` (if missing)
#   4. Creates `aqua_env` virtualenv (`--system-site-packages`) and installs `requirements.txt`
#   5. Applies low-power + UART TXD + `dtparam=audio=off` (GPIO 18 PWM) overlays
#   6. Detects whether a reboot is needed to activate I2C / audio=off / camera / Witty Pi
#      (exits with code 42 in --non-interactive mode so `deploy_to_rpi.sh` can reboot & resume)
#   7. Post-reboot: configures Witty Pi 4 L3V7 registers + 3h schedule, tests the 16-LED
#      NeoPixel ring, checks HQ Camera, and runs full hardware + backend `--self-test`
#   8. Optionally runs a live OCR test (`--test-ocr`), installs systemd (`--enable-service`),
#      or starts M12 focus preview (`--preview`)
#
# Usage:
#   ./water_meter_reader/scripts/setup_rpi.sh --backend-url http://<DOCKER_HOST_IP>:8080
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
EDGE_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
REBOOT_EXIT_CODE=42

# --- Determine real Pi user & home (works whether run directly or via sudo) ---
if [ "${EUID}" -eq 0 ] && [ -n "${SUDO_USER:-}" ] && [ "${SUDO_USER}" != "root" ]; then
  PI_USER="${SUDO_USER}"
else
  PI_USER="$(id -un)"
fi
PI_HOME="$(getent passwd "${PI_USER}" 2>/dev/null | cut -d: -f6 || true)"
if [ -z "${PI_HOME}" ]; then
  PI_HOME="${HOME}"
fi

run_root() {
  if [ "${EUID}" -eq 0 ]; then
    "$@"
  else
    sudo "$@"
  fi
}

run_root_with_env() {
  if [ "${EUID}" -eq 0 ]; then
    "$@"
  else
    sudo --preserve-env=AQUATRACK_BACKEND_URL,AQUATRACK_API_KEY,WITTYPI_DIR,DEBIAN_FRONTEND "$@"
  fi
}

run_user() {
  if [ "${EUID}" -eq 0 ] && [ "${PI_USER}" != "root" ]; then
    sudo -u "${PI_USER}" "$@"
  else
    "$@"
  fi
}

# --- Pretty output ---
if [ -t 1 ]; then
  C_BLUE='\033[1;34m'
  C_GREEN='\033[1;32m'
  C_YELLOW='\033[1;33m'
  C_RED='\033[1;31m'
  C_BOLD='\033[1m'
  C_RESET='\033[0m'
else
  C_BLUE='' C_GREEN='' C_YELLOW='' C_RED='' C_BOLD='' C_RESET=''
fi

info() { printf "${C_BLUE}[INFO]${C_RESET} %s\n" "$*"; }
ok()   { printf "${C_GREEN}[ OK ]${C_RESET} %s\n" "$*"; }
warn() { printf "${C_YELLOW}[WARN]${C_RESET} %s\n" "$*"; }
err()  { printf "${C_RED}[FAIL]${C_RESET} %s\n" "$*" >&2; }

# --- CLI options ---
ARG_BACKEND_URL=""
ARG_API_KEY=""
ARG_API_KEY_FILE=""
DELETE_API_KEY_FILE="false"
ALLOW_NO_WITTYPI="false"
SKIP_WITTYPI_INSTALL="false"
AUTO_REBOOT="false"
SKIP_REBOOT="false"
TEST_OCR="false"
START_PREVIEW="false"
ENABLE_SERVICE="false"
FORCE_PIP="false"
NON_INTERACTIVE="false"

usage() {
  cat << 'EOF'
AquaTrack Raspberry Pi Zero 2 W — Setup & Verification

Usage:
  ./scripts/setup_rpi.sh [options]

Options:
  --backend-url <url>       Docker backend URL (e.g. http://192.168.1.50:8080 or full /api/meter/ingest)
  --api-key <token>         Optional AQUATRACK_API_KEY shared secret
  --api-key-file <path>     Read AQUATRACK_API_KEY from a 0600 file (avoids CLI exposure)
  --delete-api-key-file     Remove --api-key-file immediately after reading it
  --allow-no-wittypi        Allow bench testing without Witty Pi 4 L3V7 HAT attached
  --skip-wittypi-install    Skip downloading UUGear Witty Pi 4 software
  --auto-reboot             Reboot automatically if boot overlays changed (without prompting)
  --skip-reboot             Skip reboot prompt and continue checks immediately
  --test-ocr                After self-test passes, run 1 full capture + OCR push (--no-shutdown)
  --preview                 After self-test passes, launch --preview-loop for live M12 lens focus
  --enable-service          After self-test passes, install & enable aquatrack-oneshot.service
  --force-pip               Re-run pip install -r requirements.txt even if already up to date
  --non-interactive         Run without prompts (exits with code 42 if reboot is needed)
  -h, --help                Show this help message
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --backend-url)
      [ $# -ge 2 ] || { err "--backend-url requires a value"; exit 1; }
      ARG_BACKEND_URL="$2"
      shift 2
      ;;
    --api-key)
      [ $# -ge 2 ] || { err "--api-key requires a value"; exit 1; }
      ARG_API_KEY="$2"
      shift 2
      ;;
    --api-key-file)
      [ $# -ge 2 ] || { err "--api-key-file requires a value"; exit 1; }
      ARG_API_KEY_FILE="$2"
      shift 2
      ;;
    --delete-api-key-file)
      DELETE_API_KEY_FILE="true"
      shift
      ;;
    --allow-no-wittypi)
      ALLOW_NO_WITTYPI="true"
      shift
      ;;
    --skip-wittypi-install)
      SKIP_WITTYPI_INSTALL="true"
      shift
      ;;
    --auto-reboot)
      AUTO_REBOOT="true"
      shift
      ;;
    --skip-reboot)
      SKIP_REBOOT="true"
      shift
      ;;
    --test-ocr)
      TEST_OCR="true"
      shift
      ;;
    --preview)
      START_PREVIEW="true"
      shift
      ;;
    --enable-service)
      ENABLE_SERVICE="true"
      shift
      ;;
    --force-pip)
      FORCE_PIP="true"
      shift
      ;;
    --non-interactive)
      NON_INTERACTIVE="true"
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      err "Unknown argument: $1"
      usage
      exit 1
      ;;
  esac
done

# --- Helpers ---
detect_boot_dir() {
  if [ -d /boot/firmware ]; then
    echo "/boot/firmware"
  else
    echo "/boot"
  fi
}

detect_wittypi_dir() {
  if [ -n "${WITTYPI_DIR:-}" ] && [ -d "${WITTYPI_DIR}" ]; then
    echo "${WITTYPI_DIR}"
    return
  fi
  if [ -d "${PI_HOME}/wittypi" ]; then
    echo "${PI_HOME}/wittypi"
    return
  fi
  for candidate in /home/*/wittypi; do
    if [ -d "${candidate}" ]; then
      echo "${candidate}"
      return
    fi
  done
  echo ""
}

normalize_backend_url() {
  local raw="$1"
  raw="${raw%/}"
  case "${raw}" in
    */api/meter/ingest) printf '%s' "${raw}" ;;
    *) printf '%s/api/meter/ingest' "${raw}" ;;
  esac
}

read_etc_env_var() {
  local key="$1"
  local file="/etc/aquatrack/env"
  run_root test -f "${file}" || return 0
  run_root python3 - "${file}" "${key}" << 'PYEOF' 2>/dev/null || true
import re, sys
path, key = sys.argv[1], sys.argv[2]
val = ""
with open(path, "r", encoding="utf-8", errors="ignore") as f:
    for line in f:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        if k.strip() == key:
            v = v.strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
                quote = v[0]
                v = v[1:-1]
                if quote == '"':
                    v = re.sub(r'\\(["\\])', r'\1', v)
            val = v
sys.stdout.write(val)
PYEOF
}

write_etc_env() {
  local backend_url="$1"
  local wittypi_dir="$2"
  run_root install -d -m 700 -o root -g root /etc/aquatrack
  # Read optional AQUATRACK_API_KEY from environment (never CLI argv) so it never appears in `ps`
  run_root_with_env python3 - /etc/aquatrack/env "${backend_url}" "${wittypi_dir}" << 'PYEOF'
import os, sys, tempfile
dest, backend_url, wittypi_dir = sys.argv[1:4]
api_key = os.environ.get("AQUATRACK_API_KEY", "")
def q(v: str) -> str:
    return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'
lines = [f"AQUATRACK_BACKEND_URL={q(backend_url)}"]
if wittypi_dir:
    lines.append(f"WITTYPI_DIR={q(wittypi_dir)}")
if api_key:
    lines.append(f"AQUATRACK_API_KEY={q(api_key)}")
fd, tmp = tempfile.mkstemp(dir=os.path.dirname(dest), prefix=".env.", suffix=".tmp")
try:
    os.chmod(tmp, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    os.chown(tmp, 0, 0)
    os.replace(tmp, dest)
except Exception:
    try:
        os.unlink(tmp)
    except OSError:
        pass
    raise
PYEOF
}

# Root, not the Pi user: the service saves edge_config.json as root:root 0600. Reading it as the
# Pi user failed silently and replaced the synced LED/exposure settings with defaults.
persist_edge_backend_url() {
  local url="$1"
  run_root python3 - "${EDGE_DIR}/edge_config.json" "${url}" << 'PYEOF'
import json, os, sys, tempfile
path, url = sys.argv[1], sys.argv[2]
data = {}
if os.path.isfile(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
            if isinstance(loaded, dict):
                data = loaded
    except ValueError:
        pass  # Corrupt JSON: rebuild it. Read errors must abort instead of dropping settings.
data["backend_url"] = url
data.pop("api_key", None)
fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".edge_config.", suffix=".tmp")
try:
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)
except Exception:
    try:
        os.unlink(tmp)
    except OSError:
        pass
    raise
PYEOF
}

read_edge_backend_url() {
  local cfg="${EDGE_DIR}/edge_config.json"
  [ -f "${cfg}" ] || return 0
  run_root python3 - "${cfg}" << 'PYEOF' 2>/dev/null || true
import json, sys
with open(sys.argv[1], "r", encoding="utf-8") as f:
    data = json.load(f)
val = data.get("backend_url", "")
if isinstance(val, str):
    sys.stdout.write(val)
PYEOF
}

TMP_INSTALL=""
cleanup_temp_files() {
  [ -n "${TMP_INSTALL}" ] && rm -f "${TMP_INSTALL}"
  if [ "${DELETE_API_KEY_FILE}" = "true" ] && [ -n "${ARG_API_KEY_FILE}" ]; then
    rm -f "${ARG_API_KEY_FILE}"
  fi
}
trap cleanup_temp_files EXIT

printf "${C_BOLD}=== AquaTrack Raspberry Pi Zero 2 W — Setup ===${C_RESET}\n"

# 0. Immediately enable maintenance mode so nothing shuts down while provisioning
touch /tmp/aquatrack_maintenance
ok "Maintenance mode active (/tmp/aquatrack_maintenance)"

BOOT_DIR="$(detect_boot_dir)"
BOOT_CFG="${BOOT_DIR}/config.txt"
BOOT_MAINT_MARKER="${EDGE_DIR}/.setup_created_boot_maint"

# Verify sudo works early
if [ "${EUID}" -ne 0 ]; then
  sudo -v
fi

# Resolve API key securely (CLI file > CLI arg > env > /etc/aquatrack/env)
API_KEY=""
if [ -n "${ARG_API_KEY_FILE}" ]; then
  if [ ! -f "${ARG_API_KEY_FILE}" ]; then
    err "API key file not found: ${ARG_API_KEY_FILE}"
    exit 1
  fi
  API_KEY="$(tr -d '\r\n' < "${ARG_API_KEY_FILE}")"
  if [ "${DELETE_API_KEY_FILE}" = "true" ]; then
    rm -f "${ARG_API_KEY_FILE}"
  fi
elif [ -n "${ARG_API_KEY}" ]; then
  API_KEY="${ARG_API_KEY}"
elif [ -n "${AQUATRACK_API_KEY:-}" ]; then
  API_KEY="${AQUATRACK_API_KEY}"
else
  API_KEY="$(read_etc_env_var "AQUATRACK_API_KEY")"
fi

# Resolve Backend URL (CLI arg > env > /etc/aquatrack/env > edge_config.json > prompt)
BACKEND_URL="${ARG_BACKEND_URL:-${AQUATRACK_BACKEND_URL:-}}"
if [ -z "${BACKEND_URL}" ]; then
  BACKEND_URL="$(read_etc_env_var "AQUATRACK_BACKEND_URL")"
fi
if [ -z "${BACKEND_URL}" ]; then
  BACKEND_URL="$(read_edge_backend_url)"
fi
if [ -z "${BACKEND_URL}" ]; then
  if [ "${NON_INTERACTIVE}" = "true" ]; then
    err "--backend-url is required in non-interactive mode (e.g. --backend-url http://192.168.1.50:8080)."
    exit 1
  fi
  printf "Enter AquaTrack Docker backend URL (e.g. http://192.168.1.50:8080): "
  IFS= read -r BACKEND_URL || true
fi

if [ -z "${BACKEND_URL}" ] || [[ ! "${BACKEND_URL}" =~ ^https?:// ]] || [[ "${BACKEND_URL}" == *"<"* ]]; then
  err "Invalid backend URL '${BACKEND_URL}'. Expected http://<DOCKER_HOST_IP>:<port>[/api/meter/ingest]"
  exit 1
fi
BACKEND_URL="$(normalize_backend_url "${BACKEND_URL}")"
ok "Target backend: ${BACKEND_URL}"

# Persist URL (and secret into root-only /etc/aquatrack/env) so re-running after reboot needs no flags
persist_edge_backend_url "${BACKEND_URL}"
export AQUATRACK_BACKEND_URL="${BACKEND_URL}"
if [ -n "${API_KEY}" ]; then
  export AQUATRACK_API_KEY="${API_KEY}"
fi

# Snapshot boot config hash before making changes
BOOT_CFG_HASH_BEFORE=""
if [ -f "${BOOT_CFG}" ]; then
  BOOT_CFG_HASH_BEFORE="$(sha256sum "${BOOT_CFG}" | awk '{print $1}')"
fi

# 1. Install OS packages (idempotent — skips apt if already installed)
REQUIRED_PKGS=(
  python3-picamera2
  python3-venv
  python3-dev
  build-essential
  python3-smbus2
  python3-pil
  i2c-tools
  git
  wget
)
MISSING_PKGS=()
for pkg in "${REQUIRED_PKGS[@]}"; do
  if ! dpkg -s "${pkg}" >/dev/null 2>&1; then
    MISSING_PKGS+=("${pkg}")
  fi
done

if [ "${#MISSING_PKGS[@]}" -gt 0 ]; then
  info "Installing missing OS packages: ${MISSING_PKGS[*]}"
  export DEBIAN_FRONTEND=noninteractive
  run_root apt-get update
  run_root_with_env apt-get install -y "${MISSING_PKGS[@]}"
  ok "OS packages installed"
else
  ok "All required OS packages already installed"
fi

if command -v raspi-config >/dev/null 2>&1; then
  run_root raspi-config nonint do_i2c 0 || true
fi

repair_wittypi_init_script() {
  local wittypi_dir="$1"
  local init_script="/etc/init.d/wittypi"
  local target_daemon="${wittypi_dir}/daemon.sh"
  [ -f "${init_script}" ] || return 0
  [ -f "${target_daemon}" ] || return 0

  local rc=0
  run_root python3 - "${init_script}" "${target_daemon}" << 'PYEOF' || rc=$?
import os, re, sys
init_path, target_daemon = sys.argv[1], sys.argv[2]
with open(init_path, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()
changed = False
pattern = re.compile(r"^(\s*)(\S+/daemon\.sh)(\s*(?:&.*)?\n?)$")
new_lines = []
for line in lines:
    m = pattern.match(line)
    if m and m.group(2) != target_daemon and (m.group(2).startswith("/tmp/") or not os.path.exists(m.group(2))):
        new_lines.append(f"{m.group(1)}{target_daemon}{m.group(3)}")
        changed = True
    else:
        new_lines.append(line)
if changed:
    with open(init_path, "w", encoding="utf-8") as f:
        f.writelines(new_lines)
    sys.exit(10)
sys.exit(0)
PYEOF
  if [ "${rc}" -eq 10 ]; then
    run_root systemctl daemon-reload
    ok "Repaired ${init_script} to point to ${target_daemon}"
    return 0
  elif [ "${rc}" -ne 0 ]; then
    warn "Could not inspect/repair ${init_script} (rc=${rc})"
    return 1
  fi
  return 0
}

# 2. Install UUGear Witty Pi 4 software into ~/wittypi (if missing)
WITTYPI_DIR="$(detect_wittypi_dir)"
JUST_INSTALLED_WITTYPI="false"
if [ -z "${WITTYPI_DIR}" ] && [ "${ALLOW_NO_WITTYPI}" = "false" ] && [ "${SKIP_WITTYPI_INSTALL}" = "false" ]; then
  info "UUGear Witty Pi 4 software not found — installing into ${PI_HOME}/wittypi..."
  # Download inside PI_HOME (never /tmp) because UUGear's install.sh derives the
  # /etc/init.d/wittypi daemon.sh path from $(dirname "$0").
  TMP_INSTALL="$(mktemp "${PI_HOME}/.wittypi4_install.XXXXXX.sh")"
  wget -qO "${TMP_INSTALL}" https://www.uugear.com/repo/WittyPi4/install.sh
  export DEBIAN_FRONTEND=noninteractive
  (cd "${PI_HOME}" && run_root_with_env sh "${TMP_INSTALL}" </dev/null)
  rm -f "${TMP_INSTALL}"
  TMP_INSTALL=""
  WITTYPI_DIR="$(detect_wittypi_dir)"
  if [ -n "${WITTYPI_DIR}" ]; then
    JUST_INSTALLED_WITTYPI="true"
    repair_wittypi_init_script "${WITTYPI_DIR}" || true
    ok "Installed Witty Pi 4 software at ${WITTYPI_DIR}"
  else
    warn "Witty Pi 4 installer finished, but ~/wittypi was not found automatically."
  fi
elif [ -n "${WITTYPI_DIR}" ]; then
  repair_wittypi_init_script "${WITTYPI_DIR}" || true
  ok "Witty Pi 4 software found at ${WITTYPI_DIR}"
fi

# Persist /etc/aquatrack/env (root:root 0600) now that WITTYPI_DIR is known
write_etc_env "${BACKEND_URL}" "${WITTYPI_DIR}"
if [ -n "${WITTYPI_DIR}" ]; then
  export WITTYPI_DIR
fi

# 3. Create / update AquaTrack Python virtualenv (--system-site-packages exposes apt python3-picamera2)
VENV_DIR="${EDGE_DIR}/aqua_env"
VENV_PY="${VENV_DIR}/bin/python"
REQ_FILE="${EDGE_DIR}/requirements.txt"
REQ_STAMP="${VENV_DIR}/.requirements.sha256"

if [ ! -x "${VENV_PY}" ]; then
  info "Creating Python virtualenv at ${VENV_DIR} (--system-site-packages)..."
  run_user python3 -m venv "${VENV_DIR}" --system-site-packages
fi

CUR_REQ_HASH="$(sha256sum "${REQ_FILE}" | awk '{print $1}')"
OLD_REQ_HASH=""
[ -f "${REQ_STAMP}" ] && OLD_REQ_HASH="$(cat "${REQ_STAMP}" 2>/dev/null || true)"

NEED_PIP="false"
if [ "${FORCE_PIP}" = "true" ] || [ "${CUR_REQ_HASH}" != "${OLD_REQ_HASH}" ]; then
  NEED_PIP="true"
elif ! "${VENV_PY}" -c "import rpi_ws281x, smbus2, PIL" >/dev/null 2>&1; then
  NEED_PIP="true"
fi

if [ "${NEED_PIP}" = "true" ]; then
  info "Installing Python dependencies into aqua_env (rpi-ws281x may compile briefly on Pi Zero 2 W)..."
  run_user "${VENV_DIR}/bin/pip" install --upgrade pip
  run_user "${VENV_DIR}/bin/pip" install -r "${REQ_FILE}"
  printf '%s\n' "${CUR_REQ_HASH}" | run_user tee "${REQ_STAMP}" >/dev/null
  ok "Python dependencies installed"
else
  ok "Python virtualenv already up to date"
fi

# 4. Apply boot overlays & battery tuning
chmod +x "${EDGE_DIR}/led.py" "${EDGE_DIR}/capture_and_push.py" "${EDGE_DIR}"/scripts/*.sh
info "Applying Pi Zero 2 W battery & GPIO 18 PWM tuning..."
"${EDGE_DIR}/scripts/optimize_battery_pi.sh"

# Check if reboot is required for kernel overlays to take effect
BOOT_CFG_HASH_AFTER=""
if [ -f "${BOOT_CFG}" ]; then
  BOOT_CFG_HASH_AFTER="$(sha256sum "${BOOT_CFG}" | awk '{print $1}')"
fi

REBOOT_REASONS=()
if [ -n "${BOOT_CFG_HASH_BEFORE}" ] && [ "${BOOT_CFG_HASH_BEFORE}" != "${BOOT_CFG_HASH_AFTER}" ]; then
  REBOOT_REASONS+=("${BOOT_CFG} updated (UART TXD, I2C, audio=off, camera)")
fi
if [ "${JUST_INSTALLED_WITTYPI}" = "true" ]; then
  REBOOT_REASONS+=("Witty Pi 4 daemon/overlays newly installed")
fi
if [ ! -e /dev/i2c-1 ] && [ "${ALLOW_NO_WITTYPI}" = "false" ]; then
  REBOOT_REASONS+=("/dev/i2c-1 not yet active")
fi
LSMOD_OUT="$(lsmod 2>/dev/null || true)"
if grep -Eq '^snd_bcm2835[[:space:]]' <<< "${LSMOD_OUT}"; then
  REBOOT_REASONS+=("snd_bcm2835 audio driver still loaded (blocks GPIO 18 PWM0 for NeoPixels)")
fi

if [ "${#REBOOT_REASONS[@]}" -gt 0 ] && [ "${SKIP_REBOOT}" = "false" ]; then
  warn "A reboot is required before running hardware tests:"
  for reason in "${REBOOT_REASONS[@]}"; do
    printf "  - %s\n" "${reason}"
  done

  # If aquatrack-oneshot.service is already enabled, keep Pi awake across this reboot
  if systemctl is-enabled aquatrack-oneshot.service >/dev/null 2>&1; then
    run_root touch "${BOOT_DIR}/aquatrack_maintenance"
    run_user touch "${BOOT_MAINT_MARKER}"
    info "Placed temporary ${BOOT_DIR}/aquatrack_maintenance across reboot (will auto-clean after resume)"
  fi

  if [ "${AUTO_REBOOT}" = "true" ]; then
    info "Rebooting automatically (--auto-reboot)... Re-run this script after SSH comes back."
    run_root reboot
    exit 0
  fi

  if [ "${NON_INTERACTIVE}" = "true" ]; then
    info "Exiting with code ${REBOOT_EXIT_CODE} so caller can reboot and resume."
    exit "${REBOOT_EXIT_CODE}"
  fi

  printf "\nReboot now? After reboot, re-run: %s [Y/n]: " "${EDGE_DIR}/scripts/setup_rpi.sh"
  IFS= read -r answer || true
  case "${answer}" in
    n|N|no|NO)
      warn "Skipping reboot for now. Reboot manually ('sudo reboot') and re-run ./scripts/setup_rpi.sh."
      exit 0
      ;;
    *)
      info "Rebooting now..."
      run_root reboot
      exit 0
      ;;
  esac
fi

# Clean up temporary boot maintenance flag if we created it for the reboot above
if [ -f "${BOOT_MAINT_MARKER}" ]; then
  run_root rm -f "${BOOT_DIR}/aquatrack_maintenance"
  rm -f "${BOOT_MAINT_MARKER}"
  ok "Cleared temporary post-reboot boot maintenance flag (/tmp/aquatrack_maintenance remains active)"
fi

# 5. Post-reboot Witty Pi 4 L3V7 hardware setup
if [ "${ALLOW_NO_WITTYPI}" = "false" ]; then
  info "Checking I2C bus 1 for Witty Pi 4 L3V7 (0x08)..."
  I2C_OUT="$(run_root i2cdetect -y 1 2>&1 || true)"
  if grep -Eq '(^|[[:space:]])08([[:space:]]|$)' <<< "${I2C_OUT}"; then
    ok "Detected Witty Pi 4 L3V7 at I2C 0x08"
  else
    err "Witty Pi 4 L3V7 not detected at I2C 0x08! Check the 40-pin header seating (or pass --allow-no-wittypi for bench testing without HAT)."
    printf '%s\n' "${I2C_OUT}" >&2
    exit 1
  fi

  if [ -n "${WITTYPI_DIR}" ] && [ -f /etc/init.d/wittypi ]; then
    repair_wittypi_init_script "${WITTYPI_DIR}" || true
    if ! pgrep -f "${WITTYPI_DIR}/daemon.sh" >/dev/null 2>&1; then
      info "Witty Pi daemon.sh is not running — restarting wittypi service..."
      run_root systemctl restart wittypi || warn "Failed to restart wittypi service"
      sleep 4
    fi
    if pgrep -f "${WITTYPI_DIR}/daemon.sh" >/dev/null 2>&1; then
      ok "Witty Pi daemon.sh is running"
    else
      err "Witty Pi daemon.sh failed to start! Check: sudo systemctl status wittypi"
      exit 1
    fi
  fi

  info "Configuring Witty Pi 4 L3V7 low-power registers & 3h schedule..."
  run_root_with_env "${EDGE_DIR}/scripts/setup_wittypi.sh"
  ok "Witty Pi 4 L3V7 configured and ALARM1 armed"
else
  warn "Skipping Witty Pi checks (--allow-no-wittypi)"
fi

# 6. NeoPixel Ring bench test
info "Testing 16-LED NeoPixel ring (6 anti-glare LEDs should flash warm white for 2.5s)..."
run_root "${VENV_PY}" "${EDGE_DIR}/led.py" --test
ok "NeoPixel ring test passed"

# 7. Camera detection check
CAM_CLI="$(command -v rpicam-hello || command -v libcamera-hello || true)"
if [ -n "${CAM_CLI}" ]; then
  info "Checking HQ Camera over CSI (${CAM_CLI} --list-cameras)..."
  CAM_OUT="$("${CAM_CLI}" --list-cameras 2>&1 || true)"
  if grep -qi "Available cameras" <<< "${CAM_OUT}"; then
    if grep -qi "imx477" <<< "${CAM_OUT}"; then
      ok "Detected Raspberry Pi HQ Camera (imx477)"
    else
      ok "Detected CSI camera:"
      printf '%s\n' "${CAM_OUT}"
    fi
  else
    warn "No CSI camera reported by ${CAM_CLI} --list-cameras (check 150mm CSI ribbon orientation!)."
    printf '%s\n' "${CAM_OUT}"
  fi
fi

# 8. Full non-destructive hardware + backend self-test
info "Running full hardware + Docker backend self-test..."
SELF_TEST_ARGS=(--backend-url "${BACKEND_URL}" --self-test)
if [ "${ALLOW_NO_WITTYPI}" = "true" ]; then
  SELF_TEST_ARGS+=(--allow-no-wittypi)
fi
run_root_with_env "${VENV_PY}" "${EDGE_DIR}/capture_and_push.py" "${SELF_TEST_ARGS[@]}"
ok "All hardware & backend self-tests PASSED!"

# 9. Optional 1-shot end-to-end capture & OCR test (no shutdown)
if [ "${TEST_OCR}" = "true" ]; then
  info "Running 1 live capture + backend OCR push (--no-shutdown)..."
  run_root_with_env "${VENV_PY}" "${EDGE_DIR}/capture_and_push.py" \
    --backend-url "${BACKEND_URL}" \
    --no-shutdown
  ok "Live capture + OCR push finished!"
fi

# 10. Optional systemd autonomous service installation
if [ "${ENABLE_SERVICE}" = "true" ]; then
  info "Installing & enabling aquatrack-oneshot.service..."
  # Pass optional AQUATRACK_API_KEY via preserved environment instead of CLI argv
  run_root_with_env "${EDGE_DIR}/scripts/install_service.sh" --backend-url "${BACKEND_URL}"
  ok "Service installed (maintenance mode /tmp/aquatrack_maintenance is STILL active so SSH stays open)"
fi

SETUP_UI_URL="${BACKEND_URL%/api/meter/ingest}/setup"

cat << EOF

======================================================================
  AquaTrack Raspberry Pi Setup & Self-Test Complete!
======================================================================
  Setup & Focus UI : ${SETUP_UI_URL}
  Maintenance Mode : ACTIVE (/tmp/aquatrack_maintenance — Pi stays on)

  Useful next commands on the Pi:
    1) Focus M12 lens live (refreshes ${SETUP_UI_URL} every 3s):
       sudo ${VENV_PY} ${EDGE_DIR}/capture_and_push.py --preview-loop

    2) Run 1 full capture + Vision OCR test (no shutdown):
       sudo ${VENV_PY} ${EDGE_DIR}/capture_and_push.py --no-shutdown

    3) Go autonomous (only after focusing & setting baseline in /setup):
       sudo ${EDGE_DIR}/scripts/install_service.sh --backend-url ${BACKEND_URL}
       sudo ${VENV_PY} ${EDGE_DIR}/capture_and_push.py --ensure-alarm && sudo rm -f /tmp/aquatrack_maintenance /boot/firmware/aquatrack_maintenance /boot/aquatrack_maintenance && sudo shutdown -h now
======================================================================
EOF

# 11. Optional immediate focus preview loop
if [ "${START_PREVIEW}" = "true" ]; then
  info "Starting M12 lens focus preview loop -> open ${SETUP_UI_URL} (Ctrl+C to stop)..."
  run_root_with_env "${VENV_PY}" "${EDGE_DIR}/capture_and_push.py" \
    --backend-url "${BACKEND_URL}" \
    --preview-loop
fi
