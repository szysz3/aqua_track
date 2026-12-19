# AquaTrack Backend (Docker / Python / FastAPI)

Production Dockerized REST service that receives photos and Witty Pi 4 L3V7 telemetry pushed by the battery-powered Raspberry Pi Zero 2 W, runs **1:1 circular-dial pre-processing + Hybrid CV / Vision LLM OCR** (1 L / `0.001 m³` precision via **pure-Pillow red-pointer geometry** + **Azure AI Foundry `gpt-6.1-terra`**, OpenAI, or DashScope Qwen-VL), quarantines implausible outliers with photo archiving, and exposes a flat JSON REST API for **Home Assistant**.

See also the root [README.md](../README.md).

---

## Key Features

- **1:1 Circular-Dial Image Pre-Processing (`app/image_processing.py`)**:
  - Rotates the full raw `2028×1520` sensor capture clockwise by arbitrary `rotate_deg` (`0–359°`, default `270°`) **before** cropping so oblique angles never clip the outer bezel or `x0,001` sub-dial.
  - Crops a centered 1:1 square dial frame (`center_crop_margin`, default `0.04`), applies inner-disk neutral white balance (eliminates magenta/purple casts from narrow-band WS2812B LEDs), resizes proportionally to `1024×1024` (`target_max_dim = 1024`), applies valid-disk autocontrast (`0.5%` low / `0.2%` high), selective red-pointer chroma isolation, and UnsharpMask (`radius=1.4, percent=135, threshold=2`) saved as JPEG Q92.
- **Hybrid CV + Vision LLM OCR (`app/pointer_cv.py` + `app/vision_ocr.py`)**:
  - **Deterministic Red-Pointer CV (`pointer_cv.py`)**: Locates the three Sensus 820 red analog pointers (`x0,1`, `x0,01`, `x0,001`) using translation- and tilt-invariant triangle matching, computes Chamfer-distance pivot centers, measures sharp tip angles to ~1–4° accuracy, and validates 10:1 mechanical Vernier gear lock.
  - **Bottom-Up Vision LLM (`vision_ocr.py`)**: Normalizes Azure AI Foundry project URLs (`https://<resource>.services.ai.azure.com/api/projects/<project>` → `.../openai/v1/chat/completions`), authenticates with `api-key` on `*.azure.com` (or `Authorization: Bearer` elsewhere), logs `data["usage"]` token counts (`prompt`, `completion`, `reasoning`, `total`) at `INFO`, retries transient HTTP/network failures within `LLM_TOTAL_BUDGET_SECONDS`, and uses `max_completion_tokens`, `reasoning_effort` (with HTTP 400 fallback), `response_format: {"type": "json_object"}`, and `image_url.detail: "high"` for `gpt-6.1-terra` / GPT-5/6 / o-series models (while retaining `temperature: 0.0` + `max_tokens` for legacy models like `qwen-vl-max` / `gpt-4o`).
  - **10:1 Vernier Unwrapping & CV/LLM Fusion**: `reconcile_subdial_phases()` snaps minor tick-boundary errors and flags mechanical gear conflicts; `fuse_ocr_with_cv()` refines `x0,001` on tight 3-dial lock, triggers Pass-2 LLM re-verification with explicit CV geometry hints on major-dial disagreement, and allows tightly locked plausible CV geometry to override Pass-2.
- **Plausibility Guard, Idempotency & Quarantined Photo Archive (`app/main.py`)**:
  - Deduplicates retried Pi uploads via `X-Capture-Id` (`[A-Za-z0-9._:-]{1,128}`) backed by SQLite (`readings.capture_id` partial unique index, surviving container restarts), an in-memory 32-entry LRU cache, and a reference-counted per-capture async lock.
  - Validates form telemetry ranges (`battery_voltage` `0–20`, `battery_percent` `0–100`, `temperature_c` `-50..100`, `power_mode` ∈ `{unknown, battery, usb_5v}`) and enforces a `25 MP` decoded-image pixel guard (`MAX_DECODED_IMAGE_PIXELS`).
  - Validates readings against physical plumbing limits (`validate_reading_plausibility()`); flags backward jumps > 25 L, implausible spikes, gear conflicts, CV disagreements, or low-confidence reads for 1-shot Pass-2 verification (skipped if `< 10s` remain in budget; Pass-2 failures preserve Pass 1 with `pass2_error`); quarantines failures (`accepted = 0`), archives raw + processed JPEGs under `data/images/quarantined/` (auto-pruned to `AQUATRACK_QUARANTINE_KEEP`), and still persists battery & garage pipe temperature telemetry.
- **SQLite WAL Mode + Online Backups (`app/database.py`, `scripts/backup_db.py`)**:
  - SQLite `WAL` journal mode with `busy_timeout = 5000 ms`, automatic schema migrations (including `pointer_0001`, `cv_verification`, `capture_id`), atomic baseline updates (`BEGIN IMMEDIATE`), historical API-key error scrubbing, and an online `sqlite3.Connection.backup()` script that safely drops to the DB owner UID when invoked via `docker compose exec`.
- **Production Container Hardening**: Non-root `aquatrack` user (`scripts/docker-entrypoint.sh` fixes `/app/data` ownership and drops privileges via `setpriv`), security-headers middleware (CSP on `/setup`, `nosniff`, `DENY`, `no-referrer`), optional `AQUATRACK_API_KEY` write auth (`X-API-Key` or `Authorization: Bearer`), built-in Docker `HEALTHCHECK` against `/health`, `json-file` log rotation (`10m × 3`), atomic JPEG writes, chunked 15 MB upload guard, configurable host port (`AQUATRACK_PORT`), and `/setup` live auto-refreshing focus & calibration UI.

---

## 1-Click Setup (Recommended)

Run [scripts/setup.sh](scripts/setup.sh) from the repo root (or `backend/`) to validate/configure `backend/.env`, check port conflicts, build & start Docker Compose, wait for `/health`, and print the LAN URLs + ready-to-paste Pi provisioning command:

```bash
./backend/scripts/setup.sh

# Optional: customize port, set initial manual baseline, run pytest, or reconfigure .env
./backend/scripts/setup.sh --port 8081 --baseline 1334.151 --run-tests
./backend/scripts/setup.sh --reconfigure
```

---

## Manual Deployment with Docker Compose

### 1. Configure `backend/.env`

```bash
cd backend
cp .env.example .env
nano .env
```

Key settings in `backend/.env` *(gitignored and excluded from Docker build context)*:

```dotenv
# Use 8081 if port 8080 is already used by another Docker service
AQUATRACK_PORT=8080
AQUATRACK_LOG_LEVEL=INFO
AQUATRACK_QUARANTINE_KEEP=20

# Optional shared secret for POST /api/meter/ingest and POST /api/meter/calibration
# AQUATRACK_API_KEY=<strong-random-token>

# Azure AI Foundry (`gpt-6.1-terra`)
OPENAI_API_KEY=<your-azure-ai-foundry-api-key>
LLM_BASE_URL=https://<your-resource>.services.ai.azure.com/api/projects/<your-project>/openai/v1/chat/completions
LLM_MODEL=gpt-6.1-terra
LLM_MAX_COMPLETION_TOKENS=4096
LLM_REASONING_EFFORT=medium      # or "low" to reduce latency & cut LLM cost ~35–40%
LLM_IMAGE_DETAIL=high
LLM_TIMEOUT_SECONDS=18.0         # or 30.0 for slower regions
LLM_TOTAL_BUDGET_SECONDS=45.0
LLM_TRANSIENT_RETRIES=1
```

> **Token Cap & Cost Note**:
> - Reasoning tokens count against `LLM_MAX_COMPLETION_TOKENS`. Keep `LLM_MAX_COMPLETION_TOKENS=4096` with `LLM_REASONING_EFFORT=medium` (or `2048` with `low`) so responses never hit `finish_reason="length"` with empty content.
> - On the default 4-hour schedule (6 readings/day), `gpt-6.1-terra` costs roughly **`$0.036–$0.043`/day** (~0.15–0.18 PLN/day, `$1.07–$1.29`/month) at `medium` reasoning, or **`$0.022–$0.027`/day** (~0.09–0.11 PLN/day) at `low` reasoning (Azure Global Standard vs EU Data Zone).
> - Never commit `backend/.env`; rotate your Azure API key in Azure AI Foundry if it was exposed during initial setup.

### 2. Build and Start the Container

```bash
cd backend
docker compose up -d --build
```

### 3. Verify Health & Open Setup UI

```bash
docker compose ps
docker compose logs -f aquatrack-backend
curl -s http://localhost:8080/health | python3 -m json.tool
```

Expected `/health` output:
```json
{
  "status": "ok",
  "service": "aquatrack-backend",
  "version": "2.3.0",
  "llm_model": "gpt-6.1-terra",
  "llm_endpoint_host": "your-resource.services.ai.azure.com",
  "has_api_key": true,
  "auth_enabled": false,
  "quarantined_count": 0
}
```

Open **`http://<docker-host-ip>:8080/setup`** in your browser to inspect live photos, adjust rotation/crop/LEDs/wake interval, and save your current verified meter reading under **Set Manual Baseline Reading**.

### 4. Online SQLite Backups

Run safely while the container is live (uses SQLite's online `backup()` API, retaining the newest 30 copies under `backend/data/backups/`):

```bash
cd backend
docker compose exec aquatrack-backend python scripts/backup_db.py
```

Automate daily backups via `cron` on the Docker host:
```cron
0 3 * * * cd /path/to/aqua_track/backend && docker compose exec -T aquatrack-backend python scripts/backup_db.py >/dev/null 2>&1
```

---

## Local Development & Running Tests

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt PyYAML

# Run backend + Raspberry Pi edge unit tests from repo root (via pyproject.toml)
cd .. && backend/.venv/bin/python -m pytest

# Run locally (automatically reads backend/.env)
cd backend && uvicorn app.main:app --host 0.0.0.0 --port 8080
```

---

## REST API Endpoints

When `AQUATRACK_API_KEY` is configured, write endpoints (`POST`) require `X-API-Key: <token>` or `Authorization: Bearer <token>`.

| Endpoint | Method | Auth | Description |
| :--- | :---: | :---: | :--- |
| `/health` | `GET` | No | Container healthcheck & safe Vision LLM metadata (`llm_model`, `llm_endpoint_host`, `has_api_key`, `auth_enabled`, `quarantined_count`) |
| `/api/ha/status` | `GET` | No | Flat JSON telemetry polled by Home Assistant's `rest` integration (`reading_m3`, `reading_liters`, `digital_m3`, `pointer_01/001/0001`, `delta_last_*`, `delta_24h_*`, `flow_rate_lph`, `battery_*`, `power_mode`, `temperature_c`, `confidence`, `last_ocr_status`, `leak_detected`, `alert_threshold_exceeded`, `freeze_warning`, `sensor_stale`, `last_updated`, `last_seen`) |
| `/api/meter/ingest` | `POST` | Optional | Multipart endpoint called by Pi Zero 2 W (`image` ≤ 15 MB, `battery_voltage` `0–20`, `battery_percent` `0–100`, `power_mode` ∈ `{unknown, battery, usb_5v}`, `temperature_c` `-50..100`, `skip_ocr`). Supports SQLite-persisted `X-Capture-Id` idempotency header. Returns `status`, `reading`, `telemetry`, and `edge_config` |
| `/api/meter/calibration` | `GET` / `POST` | Optional (`POST`) | Read or update `baseline_m3` (+ `force_baseline`), `rotate_deg` (`0–359`), `center_crop_margin` (`0.0–0.35`), `target_max_dim` (`256–2048`), `daily_threshold_m3`, `continuous_leak_lph`, `max_flow_m3h`, `active_led_indices`, `led_brightness`, `led_color_rgb`, `exposure_ev` (`-2.5..2.0`), and `wake_interval_minutes` (`5–1440`) |
| `/api/meter/history` | `GET` | No | Recent readings (`?limit=48`, max `500`), including `accepted`, `rejection_reason`, `raw_llm_response`, `cv_verification`, and hardware telemetry |
| `/api/meter/latest-photo` | `GET` | No | Latest raw `2028×1520` photo captured by the HQ Camera (`Cache-Control: no-store`) |
| `/api/meter/latest-processed` | `GET` | No | Latest upright `1024×1024` enhanced photo sent to CV + Vision LLM (`Cache-Control: no-store`) |
| `/api/meter/quarantined` | `GET` | No | Lists archived raw & processed JPEGs for quarantined/failed OCR reads |
| `/api/meter/quarantined/{filename}` | `GET` | No | Downloads a specific quarantined snapshot for glare/focus inspection |
| `/setup` | `GET` | No | Built-in web UI for M12 lens focus preview (3s live refresh), calibration, telemetry, quarantine links, and manual baseline entry |
