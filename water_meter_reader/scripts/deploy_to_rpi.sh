#!/usr/bin/env bash
# AquaTrack — True 1-Click Remote Raspberry Pi Provisioning (from Mac / Docker Host)
#
# Runs from your Mac or Linux Docker host over SSH:
#   1. Auto-detects this host's LAN IP, AQUATRACK_PORT, and optional AQUATRACK_API_KEY
#      from backend/.env (all overrideable via CLI flags)
#   2. Streams `water_meter_reader/` to the Raspberry Pi via tar-over-SSH
#      (no git clone or rsync required on a fresh Raspberry Pi OS Lite image!)
#   3. Runs `scripts/setup_rpi.sh` on the Pi (apt, Witty Pi 4, venv, overlays)
#   4. If boot overlays changed (I2C / UART TXD / audio=off / Witty Pi), automatically
#      reboots the Pi, waits for SSH to come back, and finishes Witty Pi setup,
#      NeoPixel LED test, HQ Camera check, and full backend `--self-test`
#
# Usage:
#   ./water_meter_reader/scripts/deploy_to_rpi.sh pi@raspberrypi.local
#   ./water_meter_reader/scripts/deploy_to_rpi.sh pi@192.168.1.77 --test-ocr
#   ./water_meter_reader/scripts/deploy_to_rpi.sh pi@192.168.1.77 --preview
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
EDGE_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
REPO_ROOT="$(cd "${EDGE_DIR}/.." && pwd)"
BACKEND_ENV="${REPO_ROOT}/backend/.env"
REBOOT_EXIT_CODE=42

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

usage() {
  cat << 'EOF'
AquaTrack — 1-Click Remote Raspberry Pi Deploy & Setup (over SSH)

Usage:
  ./water_meter_reader/scripts/deploy_to_rpi.sh <user>@<pi_host> [options]

Options:
  --backend-url <url>     Override backend URL (auto-detected from LAN IP + backend/.env)
  --api-key <token>       Override AQUATRACK_API_KEY (auto-read from backend/.env if set)
  --remote-dir <path>     Target repo directory on the Pi (default: ~/aqua_track)
  --ssh-port <port>       SSH port (default: 22)
  --ssh-key <path>        Path to SSH private key
  --allow-no-wittypi      Allow bench test without Witty Pi 4 L3V7 HAT attached
  --test-ocr              Also run 1 live capture + Vision OCR test (--no-shutdown)
  --preview               Launch live M12 lens focus preview loop after self-test passes
  --enable-service        Install & enable aquatrack-oneshot.service after self-test passes
  --sync-only             Only sync water_meter_reader/ files to the Pi and exit
  --no-reboot-wait        Do not auto-reboot/wait if the Pi requires a reboot
  -h, --help              Show this help message
EOF
}

TARGET=""
ARG_BACKEND_URL=""
ARG_API_KEY=""
REMOTE_DIR="aqua_track"
SSH_PORT=""
SSH_KEY=""
ALLOW_NO_WITTYPI="false"
TEST_OCR="false"
START_PREVIEW="false"
ENABLE_SERVICE="false"
SYNC_ONLY="false"
NO_REBOOT_WAIT="false"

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
    --remote-dir)
      [ $# -ge 2 ] || { err "--remote-dir requires a value"; exit 1; }
      REMOTE_DIR="$2"
      shift 2
      ;;
    --ssh-port)
      [ $# -ge 2 ] || { err "--ssh-port requires a value"; exit 1; }
      SSH_PORT="$2"
      shift 2
      ;;
    --ssh-key)
      [ $# -ge 2 ] || { err "--ssh-key requires a value"; exit 1; }
      SSH_KEY="$2"
      shift 2
      ;;
    --allow-no-wittypi)
      ALLOW_NO_WITTYPI="true"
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
    --sync-only)
      SYNC_ONLY="true"
      shift
      ;;
    --no-reboot-wait)
      NO_REBOOT_WAIT="true"
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    -*)
      err "Unknown option: $1"
      usage
      exit 1
      ;;
    *)
      if [ -z "${TARGET}" ]; then
        TARGET="$1"
        shift
      else
        err "Unexpected positional argument: $1"
        usage
        exit 1
      fi
      ;;
  esac
done

if [ -z "${TARGET}" ]; then
  err "Missing Raspberry Pi SSH target (e.g. pi@raspberrypi.local or <user>@192.168.1.77)."
  usage
  exit 1
fi

# --- Helpers (Bash 3.2 compatible) ---
read_env_var() {
  local key="$1"
  local file="$2"
  local line val first last
  [ -f "${file}" ] || return 0
  val=""
  while IFS= read -r line || [ -n "${line}" ]; do
    line="${line%$'\r'}"
    case "${line}" in
      \#*|"") continue ;;
    esac
    case "${line}" in
      export\ *) line="${line#export }" ;;
    esac
    case "${line}" in
      "${key}="*)
        val="${line#*=}"
        ;;
    esac
  done < "${file}"
  if [ -n "${val}" ]; then
    first="${val%"${val#?}"}"
    last="${val#"${val%?}"}"
    if { [ "${first}" = '"' ] && [ "${last}" = '"' ]; } || { [ "${first}" = "'" ] && [ "${last}" = "'" ]; }; then
      val="${val#?}"
      val="${val%?}"
    else
      val="${val%% #*}"
      val="${val%%	#*}"
    fi
  fi
  printf '%s' "${val}"
}

detect_lan_ip() {
  local iface ip=""
  if command -v ipconfig >/dev/null 2>&1 && command -v route >/dev/null 2>&1; then
    iface="$(route -n get default 2>/dev/null | awk '/interface:/{print $2; exit}')"
    if [ -n "${iface}" ]; then
      ip="$(ipconfig getifaddr "${iface}" 2>/dev/null || true)"
    fi
    if [ -z "${ip}" ]; then
      for iface in en0 en1 en2; do
        ip="$(ipconfig getifaddr "${iface}" 2>/dev/null || true)"
        [ -n "${ip}" ] && break
      done
    fi
  fi
  if [ -z "${ip}" ] && command -v ip >/dev/null 2>&1; then
    ip="$(ip route get 1.1.1.1 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src"){print $(i+1); exit}}' || true)"
  fi
  if [ -z "${ip}" ] && command -v hostname >/dev/null 2>&1; then
    ip="$(hostname -I 2>/dev/null | awk '{print $1}' || true)"
  fi
  printf '%s' "${ip}"
}

shell_quote() {
  printf "'%s'" "$(printf '%s' "$1" | sed "s/'/'\\\\''/g")"
}

# Resolve backend URL & optional API key
PORT="$(read_env_var "AQUATRACK_PORT" "${BACKEND_ENV}")"
PORT="${PORT:-8080}"

if [ -n "${ARG_BACKEND_URL}" ]; then
  BACKEND_URL="${ARG_BACKEND_URL%/}"
else
  LAN_IP="$(detect_lan_ip)"
  if [ -z "${LAN_IP}" ]; then
    err "Could not auto-detect this machine's LAN IP. Re-run with --backend-url http://<DOCKER_HOST_IP>:${PORT}"
    exit 1
  fi
  BACKEND_URL="http://${LAN_IP}:${PORT}"
fi
case "${BACKEND_URL}" in
  */api/meter/ingest) ;;
  *) BACKEND_URL="${BACKEND_URL}/api/meter/ingest" ;;
esac

API_KEY="${ARG_API_KEY}"
if [ -z "${API_KEY}" ] && [ -f "${BACKEND_ENV}" ]; then
  API_KEY="$(read_env_var "AQUATRACK_API_KEY" "${BACKEND_ENV}")"
fi

# Strip leading ~/ from REMOTE_DIR so we can safely anchor under "$HOME/" on the Pi
REMOTE_DIR_REL="${REMOTE_DIR#~/}"
REMOTE_IS_ABS="false"
case "${REMOTE_DIR}" in
  /*) REMOTE_IS_ABS="true" ;;
esac

# --- SSH ControlMaster multiplexing (prompt for password at most once) ---
CTL_DIR="$(mktemp -d /tmp/aquatrack-ssh.XXXXXX)"
chmod 700 "${CTL_DIR}"
CTL_PATH="${CTL_DIR}/cm.sock"

SSH_BASE_OPTS=(
  -o "ConnectTimeout=10"
  -o "ServerAliveInterval=15"
  -o "ServerAliveCountMax=4"
  -o "ControlMaster=auto"
  -o "ControlPath=${CTL_PATH}"
  -o "ControlPersist=10m"
)
if [ -n "${SSH_PORT}" ]; then
  SSH_BASE_OPTS+=(-p "${SSH_PORT}")
fi
if [ -n "${SSH_KEY}" ]; then
  SSH_BASE_OPTS+=(-i "${SSH_KEY}")
fi

close_ssh_master() {
  local exit_opts=(-S "${CTL_PATH}" -O exit)
  if [ -n "${SSH_PORT}" ]; then
    exit_opts+=(-p "${SSH_PORT}")
  fi
  ssh "${exit_opts[@]}" "${TARGET}" >/dev/null 2>&1 || true
  rm -f "${CTL_PATH}"
}

REMOTE_KEY_FILE=""

cleanup() {
  if [ -n "${REMOTE_KEY_FILE}" ]; then
    ssh "${SSH_BASE_OPTS[@]}" "${TARGET}" "rm -f $(shell_quote "${REMOTE_KEY_FILE}")" >/dev/null 2>&1 || true
    REMOTE_KEY_FILE=""
  fi
  close_ssh_master
  rm -rf "${CTL_DIR}"
}
trap cleanup EXIT

run_ssh() {
  ssh "${SSH_BASE_OPTS[@]}" "${TARGET}" "$@"
}

run_ssh_tty() {
  if [ -t 0 ] && [ -t 1 ]; then
    ssh -t "${SSH_BASE_OPTS[@]}" "${TARGET}" "$@"
  else
    ssh "${SSH_BASE_OPTS[@]}" "${TARGET}" "$@"
  fi
}

printf "${C_BOLD}=== AquaTrack 1-Click Remote Raspberry Pi Deploy ===${C_RESET}\n"
info "Target Pi        : ${TARGET}${SSH_PORT:+ (SSH port ${SSH_PORT})}"
info "Backend Ingest   : ${BACKEND_URL}"
info "Backend API Auth : $([ -n "${API_KEY}" ] && echo "configured (auto-loaded from backend/.env)" || echo "none (open LAN)")"

# 1. Verify SSH reachability & resolve remote path
info "Connecting to ${TARGET}..."
if [ "${REMOTE_IS_ABS}" = "true" ]; then
  REMOTE_EDGE_DIR="${REMOTE_DIR%/}/water_meter_reader"
  run_ssh "mkdir -p $(shell_quote "${REMOTE_EDGE_DIR}")"
else
  REMOTE_HOME="$(run_ssh 'printf "%s" "$HOME"')"
  REMOTE_EDGE_DIR="${REMOTE_HOME%/}/${REMOTE_DIR_REL%/}/water_meter_reader"
  run_ssh "mkdir -p $(shell_quote "${REMOTE_EDGE_DIR}")"
fi
ok "Connected to ${TARGET} (deploy dir: ${REMOTE_EDGE_DIR})"

# 2. Sync water_meter_reader/ via tar-over-SSH (works on fresh Pi OS Lite without rsync)
info "Syncing water_meter_reader/ to ${TARGET}:${REMOTE_EDGE_DIR}..."
COPYFILE_DISABLE=1 tar \
  --exclude='aqua_env' \
  --exclude='__pycache__' \
  --exclude='.pytest_cache' \
  --exclude='edge_config.json' \
  --exclude='.setup_created_boot_maint' \
  --exclude='*.pyc' \
  --exclude='*.jpg' \
  --exclude='*.jpeg' \
  --exclude='.DS_Store' \
  -C "${EDGE_DIR}" -czf - . \
  | run_ssh "tar -xzf - -C $(shell_quote "${REMOTE_EDGE_DIR}") && chmod +x $(shell_quote "${REMOTE_EDGE_DIR}")/led.py $(shell_quote "${REMOTE_EDGE_DIR}")/capture_and_push.py $(shell_quote "${REMOTE_EDGE_DIR}")/scripts/*.sh"
ok "Synced water_meter_reader/ cleanly"

if [ "${SYNC_ONLY}" = "true" ]; then
  ok "Sync complete (--sync-only)."
  exit 0
fi

# 3. Build remote setup_rpi.sh command (transfer optional API key via 0600 temp file, never CLI)
REMOTE_SETUP_ARGS="--non-interactive --backend-url $(shell_quote "${BACKEND_URL}")"
if [ "${ALLOW_NO_WITTYPI}" = "true" ]; then
  REMOTE_SETUP_ARGS="${REMOTE_SETUP_ARGS} --allow-no-wittypi"
fi
if [ "${TEST_OCR}" = "true" ]; then
  REMOTE_SETUP_ARGS="${REMOTE_SETUP_ARGS} --test-ocr"
fi
if [ "${START_PREVIEW}" = "true" ]; then
  REMOTE_SETUP_ARGS="${REMOTE_SETUP_ARGS} --preview"
fi
if [ "${ENABLE_SERVICE}" = "true" ]; then
  REMOTE_SETUP_ARGS="${REMOTE_SETUP_ARGS} --enable-service"
fi

PASS1_EXTRA=""
if [ -n "${API_KEY}" ]; then
  REMOTE_KEY_FILE="$(run_ssh 'f=$(mktemp /tmp/aquatrack_key.XXXXXX) && chmod 600 "$f" && printf "%s" "$f"')"
  printf '%s' "${API_KEY}" | run_ssh "cat > $(shell_quote "${REMOTE_KEY_FILE}") && chmod 600 $(shell_quote "${REMOTE_KEY_FILE}")"
  PASS1_EXTRA=" --api-key-file $(shell_quote "${REMOTE_KEY_FILE}") --delete-api-key-file"
fi

# 4. Pass 1: Provision OS packages, Witty Pi 4, venv, and boot overlays
info "Running 1-click setup on ${TARGET}..."
PASS1_RC=0
run_ssh_tty "$(shell_quote "${REMOTE_EDGE_DIR}/scripts/setup_rpi.sh") ${REMOTE_SETUP_ARGS}${PASS1_EXTRA}" || PASS1_RC=$?
if [ "${PASS1_RC}" -eq 0 ] || [ "${PASS1_RC}" -eq "${REBOOT_EXIT_CODE}" ]; then
  REMOTE_KEY_FILE=""
fi

if [ "${PASS1_RC}" -eq 0 ]; then
  ok "Remote Raspberry Pi provisioning & hardware self-test complete!"
  exit 0
fi

if [ "${PASS1_RC}" -ne "${REBOOT_EXIT_CODE}" ]; then
  err "Remote setup_rpi.sh failed with exit code ${PASS1_RC}."
  exit "${PASS1_RC}"
fi

# 5. Exit code 42 -> Reboot Pi cleanly, wait for SSH, and automatically finish Pass 2!
if [ "${NO_REBOOT_WAIT}" = "true" ]; then
  warn "Pi requires a reboot to activate boot overlays (--no-reboot-wait set)."
  info "Reboot the Pi manually and re-run this script to finish hardware checks."
  exit 0
fi

info "Pi updated boot overlays and needs a reboot. Rebooting ${TARGET} now..."
run_ssh_tty "sudo nohup sh -c 'sleep 1; reboot' >/dev/null 2>&1 </dev/null &" || true
close_ssh_master

info "Waiting 12s for ${TARGET} to shut down before polling SSH..."
sleep 12

info "Waiting for ${TARGET} to boot back up (up to 180s)..."
PROBE_OPTS=(-o "ConnectTimeout=3" -o "BatchMode=yes")
SSH_G_OPTS=()
if [ -n "${SSH_PORT}" ]; then
  PROBE_OPTS+=(-p "${SSH_PORT}")
  SSH_G_OPTS+=(-p "${SSH_PORT}")
fi
if [ -n "${SSH_KEY}" ]; then
  PROBE_OPTS+=(-i "${SSH_KEY}")
fi
RESOLVED_HOST="$(ssh -G ${SSH_G_OPTS[@]+"${SSH_G_OPTS[@]}"} "${TARGET}" 2>/dev/null | awk '$1=="hostname"{print $2; exit}')"
RESOLVED_HOST="${RESOLVED_HOST:-${TARGET#*@}}"
RESOLVED_PORT="$(ssh -G ${SSH_G_OPTS[@]+"${SSH_G_OPTS[@]}"} "${TARGET}" 2>/dev/null | awk '$1=="port"{print $2; exit}')"
RESOLVED_PORT="${RESOLVED_PORT:-22}"

BOOTED="false"
for attempt in $(seq 1 60); do
  if ssh "${PROBE_OPTS[@]}" "${TARGET}" "true" >/dev/null 2>&1; then
    BOOTED="true"
    break
  fi
  # If SSH key auth isn't configured (password-only), probe TCP port first then connect interactively
  if [ "${attempt}" -ge 5 ] && command -v nc >/dev/null 2>&1; then
    if nc -z -w 2 "${RESOLVED_HOST}" "${RESOLVED_PORT}" >/dev/null 2>&1; then
      info "SSH port ${RESOLVED_PORT} is open on ${RESOLVED_HOST} — reconnecting..."
      if run_ssh "true"; then
        BOOTED="true"
        break
      fi
    fi
  fi
  sleep 3
done

if [ "${BOOTED}" != "true" ]; then
  err "Timed out waiting for ${TARGET} to return after reboot."
  info "Once the Pi is reachable again, re-run this exact command to finish hardware verification."
  exit 1
fi

ok "${TARGET} is back online! Finishing Witty Pi setup, LED test & backend self-test..."

# 6. Pass 2 (post-reboot): finish hardware configuration & full verification
run_ssh_tty "$(shell_quote "${REMOTE_EDGE_DIR}/scripts/setup_rpi.sh") ${REMOTE_SETUP_ARGS} --skip-reboot"
ok "1-Click Raspberry Pi setup & verification complete!"
