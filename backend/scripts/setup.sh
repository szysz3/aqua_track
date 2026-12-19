#!/usr/bin/env bash
# AquaTrack Backend — 1-Click Setup, Build & Health Verification
#
# Runs on your Docker host (macOS or Linux):
#   1. Ensures backend/.env exists (prompts ONLY for missing/placeholder credentials
#      or when --reconfigure is passed; preserves existing secrets untouched)
#   2. Checks Docker daemon, Docker Compose, and host port conflicts
#   3. Builds & starts `aquatrack-backend` (`docker compose up -d --build`)
#   4. Polls /health until ready and verifies Vision LLM configuration
#   5. Optionally sets initial manual meter baseline (`--baseline <m3>`)
#   6. Prints Setup UI URL and the exact 1-click command to provision your Raspberry Pi
#
# Usage:
#   ./backend/scripts/setup.sh
#   ./backend/scripts/setup.sh --port 8081 --baseline 1330.45
#   ./backend/scripts/setup.sh --reconfigure
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKEND_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
REPO_ROOT="$(cd "${BACKEND_DIR}/.." && pwd)"
ENV_FILE="${BACKEND_DIR}/.env"
ENV_EXAMPLE="${BACKEND_DIR}/.env.example"

# --- Defaults / CLI flags ---
ARG_PORT=""
ARG_LLM_API_KEY=""
ARG_LLM_BASE_URL=""
ARG_LLM_MODEL=""
ARG_AQUATRACK_API_KEY=""
ARG_BASELINE=""
RECONFIGURE="false"
NON_INTERACTIVE="false"
SKIP_BUILD="false"
RUN_TESTS="false"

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
AquaTrack Backend — 1-Click Setup Script

Usage:
  ./backend/scripts/setup.sh [options]

Options:
  --port <port>             Host port to publish (sets AQUATRACK_PORT in backend/.env)
  --llm-api-key <key>       Vision LLM API key (sets OPENAI_API_KEY; visible in `ps`, prefer prompt or .env)
  --llm-base-url <url>      Vision LLM endpoint URL (sets LLM_BASE_URL)
  --llm-model <model>       Vision LLM model name (sets LLM_MODEL, default: gpt-6.1-terra)
  --api-key <token>         Optional shared secret for write endpoints (sets AQUATRACK_API_KEY; visible in `ps`)
  --baseline <m3>           Set initial manual water meter baseline (m3) after startup
  --reconfigure             Prompt to review/update backend/.env even if already configured
  --skip-build              Skip Docker image rebuild (`docker compose up -d`)
  --run-tests               Run local pytest suite before starting Docker (requires backend/.venv)
  --non-interactive         Fail instead of prompting if required credentials are missing
  -h, --help                Show this help message
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --port)
      [ $# -ge 2 ] || { err "--port requires a value"; exit 1; }
      ARG_PORT="$2"
      shift 2
      ;;
    --llm-api-key)
      [ $# -ge 2 ] || { err "--llm-api-key requires a value"; exit 1; }
      ARG_LLM_API_KEY="$2"
      shift 2
      ;;
    --llm-base-url)
      [ $# -ge 2 ] || { err "--llm-base-url requires a value"; exit 1; }
      ARG_LLM_BASE_URL="$2"
      shift 2
      ;;
    --llm-model)
      [ $# -ge 2 ] || { err "--llm-model requires a value"; exit 1; }
      ARG_LLM_MODEL="$2"
      shift 2
      ;;
    --api-key)
      [ $# -ge 2 ] || { err "--api-key requires a value"; exit 1; }
      ARG_AQUATRACK_API_KEY="$2"
      shift 2
      ;;
    --baseline)
      [ $# -ge 2 ] || { err "--baseline requires a value"; exit 1; }
      ARG_BASELINE="$2"
      shift 2
      ;;
    --reconfigure)
      RECONFIGURE="true"
      shift
      ;;
    --skip-build)
      SKIP_BUILD="true"
      shift
      ;;
    --run-tests)
      RUN_TESTS="true"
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

ACTIVE_TMP_FILE=""
cleanup_on_exit() {
  if [ -n "${ACTIVE_TMP_FILE}" ] && [ -f "${ACTIVE_TMP_FILE}" ]; then
    rm -f "${ACTIVE_TMP_FILE}"
  fi
  stty echo 2>/dev/null || true
}
trap cleanup_on_exit EXIT

# --- .env helpers (Bash 3.2 compatible, no sed escaping hazards) ---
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
  # Trim surrounding single/double quotes if present
  if [ -n "${val}" ]; then
    first="${val%"${val#?}"}"
    last="${val#"${val%?}"}"
    if { [ "${first}" = '"' ] && [ "${last}" = '"' ]; } || { [ "${first}" = "'" ] && [ "${last}" = "'" ]; }; then
      val="${val#?}"
      val="${val%?}"
    else
      # Strip inline comment preceded by whitespace
      val="${val%% #*}"
      val="${val%%	#*}"
    fi
  fi
  printf '%s' "${val}"
}

upsert_env_var() {
  local key="$1"
  local value="$2"
  local file="$3"
  local tmp_file line found="false" has_active="false"
  # Strip any stray CR/LF from value
  value="$(printf '%s' "${value}" | tr -d '\r\n')"
  if [ -f "${file}" ]; then
    while IFS= read -r line || [ -n "${line}" ]; do
      line="${line%$'\r'}"
      case "${line}" in
        "${key}="*|"export ${key}="*) has_active="true"; break ;;
      esac
    done < "${file}"
  fi
  tmp_file="$(mktemp "${file}.tmp.XXXXXX")"
  ACTIVE_TMP_FILE="${tmp_file}"
  chmod 600 "${tmp_file}"
  if [ -f "${file}" ]; then
    while IFS= read -r line || [ -n "${line}" ]; do
      line="${line%$'\r'}"
      if [ "${found}" = "false" ] && [ "${has_active}" = "true" ] && {
        case "${line}" in
          "${key}="*|"export ${key}="*) true ;;
          *) false ;;
        esac
      }; then
        printf '%s=%s\n' "${key}" "${value}" >> "${tmp_file}"
        found="true"
      elif [ "${found}" = "false" ] && [ "${has_active}" = "false" ] && {
        case "${line}" in
          "# ${key}="*|"#${key}="*) true ;;
          *) false ;;
        esac
      }; then
        printf '%s=%s\n' "${key}" "${value}" >> "${tmp_file}"
        found="true"
      else
        printf '%s\n' "${line}" >> "${tmp_file}"
      fi
    done < "${file}"
  fi
  if [ "${found}" = "false" ]; then
    printf '%s=%s\n' "${key}" "${value}" >> "${tmp_file}"
  fi
  mv "${tmp_file}" "${file}"
  ACTIVE_TMP_FILE=""
  chmod 600 "${file}"
}

validate_port() {
  local port="$1"
  case "${port}" in
    ''|*[!0-9]*)
      err "Invalid AQUATRACK_PORT='${port}' (expected integer 1-65535)"
      exit 1
      ;;
  esac
  if [ "${port}" -lt 1 ] || [ "${port}" -gt 65535 ]; then
    err "Invalid AQUATRACK_PORT='${port}' (must be between 1 and 65535)"
    exit 1
  fi
}

read_secret() {
  local prompt="$1"
  local secret=""
  trap 'stty echo 2>/dev/null || true' INT TERM
  printf "%s" "${prompt}" >&2
  stty -echo 2>/dev/null || true
  IFS= read -r secret || true
  stty echo 2>/dev/null || true
  printf "\n" >&2
  trap - INT TERM
  printf '%s' "${secret}"
}

is_placeholder_value() {
  local val="$1"
  [ -z "${val}" ] && return 0
  case "${val}" in
    *your_*|*change_me*|*"<"*|*">"*) return 0 ;;
  esac
  return 1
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
  printf '%s' "${ip:-<DOCKER_HOST_IP>}"
}

port_in_use_by_other() {
  local port="$1"
  local docker_ports ss_out
  # If aquatrack-backend itself already owns this port, that's fine (we are recreating it)
  docker_ports="$(docker ps --filter "name=^/aquatrack-backend$" --format '{{.Ports}}' 2>/dev/null || true)"
  if grep -Fq ":${port}->" <<< "${docker_ports}"; then
    return 1
  fi
  if command -v lsof >/dev/null 2>&1; then
    lsof -nP -iTCP:"${port}" -sTCP:LISTEN >/dev/null 2>&1 && return 0
  elif command -v ss >/dev/null 2>&1; then
    ss_out="$(ss -tln 2>/dev/null | awk '{print $4}' || true)"
    grep -Eq "(:|\\.)${port}$" <<< "${ss_out}" && return 0
  fi
  return 1
}

printf "${C_BOLD}=== AquaTrack Backend 1-Click Setup ===${C_RESET}\n"

# 1. Prerequisites
if ! command -v docker >/dev/null 2>&1; then
  err "Docker CLI not found. Install Docker Desktop (macOS) or Docker Engine (Linux) first."
  exit 1
fi
if ! docker info >/dev/null 2>&1; then
  err "Docker daemon is not running. Start Docker Desktop / dockerd and re-run this script."
  exit 1
fi

COMPOSE_CMD=()
if docker compose version >/dev/null 2>&1; then
  COMPOSE_CMD=(docker compose)
elif command -v docker-compose >/dev/null 2>&1; then
  COMPOSE_CMD=(docker-compose)
else
  err "Neither 'docker compose' nor 'docker-compose' was found."
  exit 1
fi
ok "Docker ready (${COMPOSE_CMD[*]})"

# 2. Prepare backend/.env
if [ ! -f "${ENV_FILE}" ]; then
  if [ -f "${ENV_EXAMPLE}" ]; then
    cp "${ENV_EXAMPLE}" "${ENV_FILE}"
    chmod 600 "${ENV_FILE}"
    info "Created ${ENV_FILE} from .env.example"
  else
    touch "${ENV_FILE}"
    chmod 600 "${ENV_FILE}"
  fi
else
  chmod 600 "${ENV_FILE}" 2>/dev/null || true
fi

# Apply explicit CLI overrides first
[ -n "${ARG_PORT}" ] && upsert_env_var "AQUATRACK_PORT" "${ARG_PORT}" "${ENV_FILE}"
[ -n "${ARG_LLM_API_KEY}" ] && upsert_env_var "OPENAI_API_KEY" "${ARG_LLM_API_KEY}" "${ENV_FILE}"
[ -n "${ARG_LLM_BASE_URL}" ] && upsert_env_var "LLM_BASE_URL" "${ARG_LLM_BASE_URL}" "${ENV_FILE}"
[ -n "${ARG_LLM_MODEL}" ] && upsert_env_var "LLM_MODEL" "${ARG_LLM_MODEL}" "${ENV_FILE}"
[ -n "${ARG_AQUATRACK_API_KEY}" ] && upsert_env_var "AQUATRACK_API_KEY" "${ARG_AQUATRACK_API_KEY}" "${ENV_FILE}"

CUR_PORT="$(read_env_var "AQUATRACK_PORT" "${ENV_FILE}")"
CUR_PORT="${CUR_PORT:-8080}"
CUR_OPENAI_KEY="$(read_env_var "OPENAI_API_KEY" "${ENV_FILE}")"
CUR_LLM_KEY="$(read_env_var "LLM_API_KEY" "${ENV_FILE}")"
CUR_ACTIVE_KEY="${CUR_LLM_KEY:-${CUR_OPENAI_KEY}}"
CUR_LLM_URL="$(read_env_var "LLM_BASE_URL" "${ENV_FILE}")"
CUR_LLM_MODEL="$(read_env_var "LLM_MODEL" "${ENV_FILE}")"
CUR_LLM_MODEL="${CUR_LLM_MODEL:-gpt-6.1-terra}"
CUR_API_KEY="$(read_env_var "AQUATRACK_API_KEY" "${ENV_FILE}")"

# Prompt only if values are missing/placeholder or --reconfigure was requested
NEEDS_PROMPT="false"
if [ "${RECONFIGURE}" = "true" ] || is_placeholder_value "${CUR_ACTIVE_KEY}" || is_placeholder_value "${CUR_LLM_URL}"; then
  NEEDS_PROMPT="true"
fi

if [ "${NEEDS_PROMPT}" = "true" ]; then
  if [ "${NON_INTERACTIVE}" = "true" ]; then
    err "backend/.env has missing or placeholder LLM credentials. Pass --llm-api-key and --llm-base-url (or edit ${ENV_FILE})."
    exit 1
  fi
  info "Configuring backend/.env (press Enter to keep current value shown in brackets):"

  printf "Host port [%s]: " "${CUR_PORT}"
  IFS= read -r input_port || true
  if [ -n "${input_port}" ]; then
    CUR_PORT="${input_port}"
    upsert_env_var "AQUATRACK_PORT" "${CUR_PORT}" "${ENV_FILE}"
  fi

  default_url="${CUR_LLM_URL}"
  if is_placeholder_value "${default_url}"; then
    default_url="https://api.openai.com/v1/chat/completions"
  fi
  printf "LLM_BASE_URL [%s]: " "${default_url}"
  IFS= read -r input_url || true
  if [ -n "${input_url}" ]; then
    CUR_LLM_URL="${input_url}"
    upsert_env_var "LLM_BASE_URL" "${CUR_LLM_URL}" "${ENV_FILE}"
  elif is_placeholder_value "${CUR_LLM_URL}"; then
    CUR_LLM_URL="${default_url}"
    upsert_env_var "LLM_BASE_URL" "${CUR_LLM_URL}" "${ENV_FILE}"
  fi

  printf "LLM_MODEL [%s]: " "${CUR_LLM_MODEL}"
  IFS= read -r input_model || true
  if [ -n "${input_model}" ]; then
    CUR_LLM_MODEL="${input_model}"
    upsert_env_var "LLM_MODEL" "${CUR_LLM_MODEL}" "${ENV_FILE}"
  fi

  if is_placeholder_value "${CUR_ACTIVE_KEY}"; then
    input_key="$(read_secret "Vision LLM API Key (hidden): ")"
  else
    input_key="$(read_secret "Vision LLM API Key (hidden; Enter to keep existing): ")"
  fi
  if [ -n "${input_key}" ]; then
    CUR_ACTIVE_KEY="${input_key}"
    upsert_env_var "OPENAI_API_KEY" "${CUR_ACTIVE_KEY}" "${ENV_FILE}"
  fi

  if is_placeholder_value "${CUR_ACTIVE_KEY}"; then
    err "Vision LLM API key is required to run OCR. Please re-run and provide a valid key."
    exit 1
  fi

  if [ "${RECONFIGURE}" = "true" ]; then
    input_auth="$(read_secret "Optional AQUATRACK_API_KEY for LAN auth (hidden; Enter to keep current): ")"
    if [ -n "${input_auth}" ]; then
      CUR_API_KEY="${input_auth}"
      upsert_env_var "AQUATRACK_API_KEY" "${CUR_API_KEY}" "${ENV_FILE}"
    fi
  fi
else
  ok "Using existing backend/.env (port=${CUR_PORT}, model=${CUR_LLM_MODEL}, API key set)"
fi

# Validate port number
validate_port "${CUR_PORT}"

if port_in_use_by_other "${CUR_PORT}"; then
  warn "Port ${CUR_PORT} is already in use by another process on this host!"
  if [ "${NON_INTERACTIVE}" = "true" ]; then
    err "Re-run with --port <free_port> (e.g. --port 8081)."
    exit 1
  fi
  printf "Enter an alternative port (e.g. 8081) or press Enter to try %s anyway: " "${CUR_PORT}"
  IFS= read -r alt_port || true
  if [ -n "${alt_port}" ]; then
    validate_port "${alt_port}"
    CUR_PORT="${alt_port}"
    upsert_env_var "AQUATRACK_PORT" "${CUR_PORT}" "${ENV_FILE}"
    ok "Updated AQUATRACK_PORT=${CUR_PORT} in backend/.env"
  fi
fi

# 3. Optional local unit tests
if [ "${RUN_TESTS}" = "true" ]; then
  if [ -x "${BACKEND_DIR}/.venv/bin/python" ]; then
    info "Running backend & edge unit tests..."
    (cd "${BACKEND_DIR}" && .venv/bin/python -m pytest tests/ ../water_meter_reader/tests/ -q)
    ok "Unit tests passed"
  else
    warn "Skipping --run-tests (no ${BACKEND_DIR}/.venv found)"
  fi
fi

# 4. Build & start Docker container
mkdir -p "${BACKEND_DIR}/data/images/quarantined" "${BACKEND_DIR}/data/backups"

if [ "${SKIP_BUILD}" = "true" ]; then
  info "Starting aquatrack-backend container (without rebuild)..."
  (cd "${BACKEND_DIR}" && "${COMPOSE_CMD[@]}" up -d)
else
  info "Building and starting aquatrack-backend container..."
  (cd "${BACKEND_DIR}" && "${COMPOSE_CMD[@]}" up -d --build)
fi

# 5. Wait for /health
HEALTH_URL="http://127.0.0.1:${CUR_PORT}/health"
info "Waiting for backend health at ${HEALTH_URL}..."
HEALTH_JSON=""
for _attempt in $(seq 1 45); do
  if HEALTH_JSON="$(curl -fsS --max-time 2 "${HEALTH_URL}" 2>/dev/null)"; then
    break
  fi
  sleep 1
done

if [ -z "${HEALTH_JSON}" ]; then
  err "Backend did not become healthy within 45s. Recent container logs:"
  (cd "${BACKEND_DIR}" && "${COMPOSE_CMD[@]}" logs --tail=40 aquatrack-backend) || true
  exit 1
fi

ok "Backend is healthy!"
if command -v python3 >/dev/null 2>&1; then
  printf '%s' "${HEALTH_JSON}" | python3 -m json.tool
  HAS_KEY="$(printf '%s' "${HEALTH_JSON}" | python3 -c 'import json,sys; print(str(json.load(sys.stdin).get("has_api_key", False)).lower())')"
  if [ "${HAS_KEY}" != "true" ]; then
    warn "Backend reports has_api_key=false! Vision OCR will fail until OPENAI_API_KEY is set in backend/.env."
  fi
else
  printf '%s\n' "${HEALTH_JSON}"
fi

# 6. Optional initial manual baseline
if [ -n "${ARG_BASELINE}" ]; then
  if ! printf '%s' "${ARG_BASELINE}" | grep -Eq '^[0-9]+(\.[0-9]+)?$'; then
    err "Invalid --baseline '${ARG_BASELINE}' (expected non-negative number in m3, e.g. 1330.45)"
    exit 1
  fi
  info "Setting manual water meter baseline to ${ARG_BASELINE} m3..."
  # Pass optional X-API-Key via stdin (-K -) so it is never exposed in process arguments (`ps`)
  {
    printf 'header = "Content-Type: application/json"\n'
    if [ -n "${CUR_API_KEY}" ]; then
      escaped_key="${CUR_API_KEY//\\/\\\\}"
      escaped_key="${escaped_key//\"/\\\"}"
      printf 'header = "X-API-Key: %s"\n' "${escaped_key}"
    fi
  } | curl -fsS -K - -X POST "http://127.0.0.1:${CUR_PORT}/api/meter/calibration" \
    -d "{\"baseline_m3\": ${ARG_BASELINE}, \"force_baseline\": true}" >/dev/null
  ok "Baseline reading saved (${ARG_BASELINE} m3)"
fi

# 7. Summary & next 1-click Pi command
LAN_IP="$(detect_lan_ip)"
INGEST_URL="http://${LAN_IP}:${CUR_PORT}/api/meter/ingest"
SETUP_URL="http://${LAN_IP}:${CUR_PORT}/setup"
HA_URL="http://${LAN_IP}:${CUR_PORT}/api/ha/status"

cat << EOF

======================================================================
  AquaTrack Backend Ready!
======================================================================
  Setup & Focus UI : ${SETUP_URL}
  Ingest Endpoint  : ${INGEST_URL}
  Home Assistant   : ${HA_URL}
  Config File      : ${ENV_FILE}

  Next — 1-Click Raspberry Pi Provisioning (run from this machine):
    ${REPO_ROOT}/water_meter_reader/scripts/deploy_to_rpi.sh <pi_user>@<pi_ip_or_hostname>

  Or directly on the Raspberry Pi:
    ./water_meter_reader/scripts/setup_rpi.sh --backend-url ${INGEST_URL}
======================================================================
EOF
