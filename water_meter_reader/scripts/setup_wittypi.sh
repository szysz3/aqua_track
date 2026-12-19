#!/usr/bin/env bash
# Configures Witty Pi 4 L3V7 hardware registers and schedule.wpi for autonomous
# long-life battery operation. Automatically detects the Witty Pi install folder
# for any Pi username (e.g. `pi`, custom users, etc.).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")/.." && pwd)"

if [ ! -x "${SCRIPT_DIR}/aqua_env/bin/python" ]; then
  echo "Error: virtualenv not found at ${SCRIPT_DIR}/aqua_env/bin/python"
  echo "Create it first with: python3 -m venv aqua_env --system-site-packages && aqua_env/bin/pip install -r requirements.txt"
  exit 1
fi

detect_wittypi_dir() {
  if [ -n "${WITTYPI_DIR:-}" ] && [ -d "${WITTYPI_DIR}" ]; then
    echo "${WITTYPI_DIR}"
    return
  fi
  if [ -n "${SUDO_USER:-}" ] && [ -d "/home/${SUDO_USER}/wittypi" ]; then
    echo "/home/${SUDO_USER}/wittypi"
    return
  fi
  if [ -d "${HOME}/wittypi" ]; then
    echo "${HOME}/wittypi"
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

WITTYPI_DIR="$(detect_wittypi_dir)"

echo "=== Configuring Witty Pi 4 L3V7 for AquaTrack ==="

# 1. Program I2C low-power & LiPo protection registers (fails fast if HAT/I2C is unreachable):
#    LED blink OFF (REG 20=0), dummy load OFF (REG 23=0), pulse=20s (REG 18=20),
#    3.2V LiPo cutoff (REG 19=32), L3V7 USB-C auto-boot OFF (REG 22=0 on fw 0x37).
sudo "${SCRIPT_DIR}/aqua_env/bin/python" "${SCRIPT_DIR}/capture_and_push.py" --configure-wittypi

# 2. Install periodic schedule.wpi (every 3 hours = 8x/day; auto-updated if changed in /setup UI).
#    Uses UUGear's `ON M2 WAIT` pattern so Witty Pi programs ONLY the next startup alarm (ALARM1)
#    without leaving a conflicting pending shutdown alarm (ALARM2) when AquaTrack powers off at ~25s.
#    Shutdown is triple-guarded by capture_and_push.py, SIGALRM (85s), and systemd ExecStopPost (120s).
if [ -n "${WITTYPI_DIR}" ] && [ -d "${WITTYPI_DIR}" ]; then
  cat << 'EOF' | sudo tee "${WITTYPI_DIR}/schedule.wpi" >/dev/null
# Managed by AquaTrack (wake_interval_minutes=180)
BEGIN 2026-01-01 00:00:00
END   2035-12-31 23:59:59
ON    M2 WAIT
OFF   H2 M58
EOF
  echo "Wrote ${WITTYPI_DIR}/schedule.wpi"

  if [ -x "${WITTYPI_DIR}/runScript.sh" ]; then
    (cd "${WITTYPI_DIR}" && sudo ./runScript.sh)
    echo "Activated Witty Pi RTC schedule!"
  fi
else
  echo "Warning: Witty Pi directory not found under /home/*/wittypi. Install UUGear Witty Pi 4 software first:"
  echo "  wget https://www.uugear.com/repo/WittyPi4/install.sh && sudo sh install.sh"
fi
