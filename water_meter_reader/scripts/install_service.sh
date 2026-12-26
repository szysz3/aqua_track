#!/usr/bin/env bash
# Renders and installs `aquatrack-oneshot.service` using the actual repo path,
# detected Witty Pi directory, and your Docker backend ingest URL.
#
# Usage:
#   sudo ./scripts/install_service.sh --backend-url http://192.168.1.50:8080/api/meter/ingest [--api-key <token>]
set -euo pipefail

if [ "${EUID}" -ne 0 ]; then
  echo "Error: run with sudo (e.g. sudo ./scripts/install_service.sh --backend-url http://<DOCKER_HOST_IP>:8080/api/meter/ingest)"
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BACKEND_URL="${AQUATRACK_BACKEND_URL:-}"
API_KEY="${AQUATRACK_API_KEY:-}"
ENABLE_NOW="true"

while [ $# -gt 0 ]; do
  case "$1" in
    --backend-url)
      if [ $# -lt 2 ] || [ -z "${2:-}" ]; then
        echo "Error: --backend-url requires a value"
        exit 1
      fi
      BACKEND_URL="$2"
      shift 2
      ;;
    --api-key)
      if [ $# -lt 2 ] || [ -z "${2:-}" ]; then
        echo "Error: --api-key requires a value"
        exit 1
      fi
      API_KEY="$2"
      shift 2
      ;;
    --no-enable)
      ENABLE_NOW="false"
      shift
      ;;
    *)
      echo "Unknown argument: $1"
      exit 1
      ;;
  esac
done

if [ -z "${BACKEND_URL}" ]; then
  read -r -p "Enter AquaTrack backend ingest URL (e.g. http://192.168.1.50:8080/api/meter/ingest): " BACKEND_URL
fi

if [[ ! "${BACKEND_URL}" =~ ^https?:// ]] || [[ "${BACKEND_URL}" == *"<"* ]]; then
  echo "Error: invalid backend URL '${BACKEND_URL}'. Expected http://<DOCKER_HOST_IP>:<port>/api/meter/ingest"
  exit 1
fi

# Auto-append /api/meter/ingest if user provided only the base host:port URL
if [[ "${BACKEND_URL}" != */api/meter/ingest ]]; then
  BACKEND_URL="${BACKEND_URL%/}/api/meter/ingest"
  echo "Note: normalized backend URL to ${BACKEND_URL}"
fi

if [ ! -x "${SCRIPT_DIR}/aqua_env/bin/python" ]; then
  echo "Error: virtualenv not found at ${SCRIPT_DIR}/aqua_env/bin/python"
  echo "Create it first with: python3 -m venv aqua_env --system-site-packages && aqua_env/bin/pip install -r requirements.txt"
  exit 1
fi

WITTYPI_DIR=""
if [ -n "${SUDO_USER:-}" ] && [ -d "/home/${SUDO_USER}/wittypi" ]; then
  WITTYPI_DIR="/home/${SUDO_USER}/wittypi"
else
  for candidate in /home/*/wittypi; do
    if [ -d "${candidate}" ]; then
      WITTYPI_DIR="${candidate}"
      break
    fi
  done
fi

_env_quote() {
  local val="$1"
  val="${val//\\/\\\\}"
  val="${val//\"/\\\"}"
  printf '"%s"' "${val}"
}

ENV_DIR="/etc/aquatrack"
ENV_FILE="${ENV_DIR}/env"
install -d -m 700 -o root -g root "${ENV_DIR}"
{
  printf 'AQUATRACK_BACKEND_URL=%s\n' "$(_env_quote "${BACKEND_URL}")"
  if [ -n "${WITTYPI_DIR}" ]; then
    printf 'WITTYPI_DIR=%s\n' "$(_env_quote "${WITTYPI_DIR}")"
  fi
  if [ -n "${API_KEY}" ]; then
    printf 'AQUATRACK_API_KEY=%s\n' "$(_env_quote "${API_KEY}")"
  fi
} > "${ENV_FILE}"
chmod 600 "${ENV_FILE}"
chown root:root "${ENV_FILE}"

SERVICE_DEST="/etc/systemd/system/aquatrack-oneshot.service"
cat << EOF > "${SERVICE_DEST}"
[Unit]
Description=AquaTrack One-Shot Battery Water Meter Capture & Push
After=network-online.target wittypi.service
Wants=network-online.target

[Service]
Type=oneshot
User=root
WorkingDirectory=${SCRIPT_DIR}
Environment="PYTHONUNBUFFERED=1"
EnvironmentFile=${ENV_FILE}
TimeoutStartSec=120
# Also bounds ExecStopPost: a timeout there would skip the final shutdown and drain the LiPo.
TimeoutStopSec=180
StandardOutput=journal
StandardError=journal
ExecStart=${SCRIPT_DIR}/aqua_env/bin/python ${SCRIPT_DIR}/capture_and_push.py
# Hardware battery safeguard: even if Python crashes or TimeoutStartSec=120 kills ExecStart,
# wait for Witty Pi boot scripts (syncTime.sh/beforeScript.sh/runScript.sh) and ensure a future
# ALARM1 is armed over I2C before powering off cleanly. --ensure-alarm exits non-zero when it could
# not verify a wakeup, which triggers one last runScript.sh; then power off to protect the battery,
# unless maintenance mode is active so the 10,000 mAh LiPo never drains or strands offline.
ExecStopPost=/bin/sh -c 'if [ "\${AQUATRACK_MAINTENANCE:-0}" != "1" ] && [ ! -e /boot/firmware/aquatrack_maintenance ] && [ ! -e /boot/aquatrack_maintenance ] && [ ! -e /tmp/aquatrack_maintenance ]; then ${SCRIPT_DIR}/aqua_env/bin/python ${SCRIPT_DIR}/capture_and_push.py --ensure-alarm || { i=0; while pgrep -f "^[^ ]*sh [^ ]*(syncTime|beforeScript|runScript)[.]sh" >/dev/null 2>&1 && [ "\$i" -lt 15 ]; do sleep 1; i=\$((i+1)); done; if [ -n "\${WITTYPI_DIR:-}" ] && [ -f "\${WITTYPI_DIR}/schedule.wpi" ] && [ -f "\${WITTYPI_DIR}/runScript.sh" ]; then (cd "\${WITTYPI_DIR}" && timeout 30 /bin/bash ./runScript.sh) || true; fi; }; /sbin/shutdown -h now; fi'

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
if [ "${ENABLE_NOW}" = "true" ]; then
  systemctl enable aquatrack-oneshot.service
  echo "Installed & enabled ${SERVICE_DEST}"
else
  echo "Installed ${SERVICE_DEST} (not enabled; run 'sudo systemctl enable aquatrack-oneshot.service' when ready)"
fi

echo "  WorkingDirectory : ${SCRIPT_DIR}"
echo "  Backend URL      : ${BACKEND_URL}"
echo "  Witty Pi dir     : ${WITTYPI_DIR:-auto-detect at runtime}"
echo "  API Key auth     : $([ -n "${API_KEY}" ] && echo "configured" || echo "none (open LAN)")"
echo ""
echo "Reminder: remove maintenance flags (/tmp/aquatrack_maintenance, /boot/firmware/aquatrack_maintenance, /boot/aquatrack_maintenance) before shutting down for autonomous RTC wake mode."
