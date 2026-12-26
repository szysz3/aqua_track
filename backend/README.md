# AquaTrack Backend

Dockerized Python/FastAPI service that receives meter photos and Witty Pi 4 L3V7 telemetry from the Raspberry Pi edge client, runs circular-dial preprocessing plus Hybrid CV / Vision LLM OCR (`0.001 m³` / 1 L precision), quarantines implausible outliers, and exposes a flat JSON status endpoint for Home Assistant.

## Pipeline Overview

- **Image preprocessing (`app/image_processing.py`)**: Pure-Pillow pipeline with a 25 MP decoded-pixel guard. Rotates the raw `2028×1520` sensor image clockwise by `rotate_deg` (`0–359°`, default `270°`) before cropping to a centered 1:1 dial square (`center_crop_margin`, default `0.04`), applies inner-disk neutral white balance, resizes to `1024×1024`, stretches contrast on valid dial pixels, selectively boosts red pointers, and applies UnsharpMask → JPEG Q92.
- **Hybrid CV + Vision LLM (`app/pointer_cv.py`, `app/vision_ocr.py`)**: Pure-Pillow red-pointer geometry detects the three Sensus 820 analog pointers (`x0,1`, `x0,01`, `x0,001`) and checks 10:1 Vernier gear lock. The Vision LLM reads all four registers bottom-up from the single `1024×1024` image, with deterministic Vernier phase unwrapping, roller rollover handling, CV/LLM cross-verification, and a 1-shot Pass-2 verification retry on conflicts or low-confidence reads. Supports Azure AI Foundry (`api-key`, `max_completion_tokens`, `reasoning_effort` with HTTP 400 fallback), OpenAI, and DashScope Qwen-VL.
- **Plausibility, idempotency, and quarantine (`app/main.py`)**: Deduplicates retried Pi uploads via `X-Capture-Id` (persisted in SQLite across restarts, with an in-memory LRU and per-capture async lock). Rejects backward jumps (`> 25 L`), flow spikes above `max_flow_m3h`, and low-confidence jumps (`> 50 L`) into quarantined status (`accepted = 0`). Jumps above `0.5 m³` need two agreeing passes or a second agreeing photo, and wait while the m³ roller is turning. If a misread still gets accepted, three agreeing photos over at least an hour undo it automatically (never a manual baseline). Quarantining archives raw and processed JPEGs under `data/images/quarantined/` (pruned to `AQUATRACK_QUARANTINE_KEEP`) while still saving battery and temperature telemetry.
- **Storage and container hardening (`app/database.py`, `Dockerfile`)**: SQLite `WAL` mode (`busy_timeout = 5000 ms`), automatic schema migrations, atomic baseline updates (`BEGIN IMMEDIATE`), API-key redaction on logs/DB error strings, non-root `aquatrack` container user (`setpriv`), security headers (CSP on `/setup`, `nosniff`, `DENY`, `no-referrer`), optional `AQUATRACK_API_KEY` write auth, 15 MB chunked upload cap, and built-in Docker `HEALTHCHECK`.

## Setup

### Automated Setup

Run [scripts/setup.sh](scripts/setup.sh) from the repo root to configure `backend/.env`, check port conflicts, build and start Docker Compose, wait for `/health`, and print LAN URLs:

```bash
./backend/scripts/setup.sh

# Optional flags:
./backend/scripts/setup.sh --port 8081 --baseline 1334.151 --run-tests
./backend/scripts/setup.sh --reconfigure
```

### Manual Docker Compose

1. Create `backend/.env` from [.env.example](.env.example):
   ```bash
   cd backend
   cp .env.example .env
   ```
   Key variables:
   ```dotenv
   AQUATRACK_PORT=8080
   AQUATRACK_LOG_LEVEL=INFO
   AQUATRACK_QUARANTINE_KEEP=20
   # Optional shared secret for POST /api/meter/ingest and POST /api/meter/calibration:
   # AQUATRACK_API_KEY=<strong-random-token>

   OPENAI_API_KEY=<your-api-key>
   LLM_BASE_URL=https://<resource>.services.ai.azure.com/api/projects/<project>/openai/v1/chat/completions
   LLM_MODEL=gpt-6.1-terra
   LLM_MAX_COMPLETION_TOKENS=4096
   LLM_REASONING_EFFORT=medium      # or "low" with 2048 to cut latency & cost ~35-40%
   LLM_IMAGE_DETAIL=high
   LLM_TIMEOUT_SECONDS=18.0
   LLM_TOTAL_BUDGET_SECONDS=45.0
   LLM_TRANSIENT_RETRIES=1
   DEFAULT_DAILY_THRESHOLD_M3=4.5
   ```
   To use **OpenAI direct** instead of Azure AI Foundry, set `LLM_BASE_URL=https://api.openai.com/v1/chat/completions` and `LLM_MODEL=gpt-4o-mini` (or another vision-capable model; see [.env.example](.env.example) for DashScope Qwen-VL as well).

   > **Reasoning token budget:** Hidden reasoning tokens count against `LLM_MAX_COMPLETION_TOKENS`. Keep `4096` when `LLM_REASONING_EFFORT=medium` (or pair `low` with `2048`). Pairing `medium` with a small cap like `1024` can return empty content with `finish_reason="length"`.

2. Build and start:
   ```bash
   docker compose up -d --build
   curl -s http://localhost:8080/health | python3 -m json.tool
   ```
   Expected `/health` shape:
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
3. Open `http://<DOCKER_HOST_IP>:8080/setup` to check live previews, adjust rotation/crop/LEDs/wake interval, and record an initial manual baseline.

## REST API Reference

Base URL: `http://<DOCKER_HOST_IP>:8080` (or `AQUATRACK_PORT`). When `AQUATRACK_API_KEY` is set, write (`POST`) endpoints require `X-API-Key: <token>` or `Authorization: Bearer <token>`. Read endpoints remain open on the LAN.

| Endpoint | Method | Auth | Purpose |
| :--- | :---: | :---: | :--- |
| `/health` | `GET` | No | Healthcheck, active `llm_model`, `llm_endpoint_host`, `has_api_key`, `auth_enabled`, `quarantined_count` |
| `/setup` | `GET` | No | Browser UI for live M12 focus preview (3s auto-refresh), telemetry, calibration, quarantine links, and manual baseline |
| `/api/ha/status` | `GET` | No | Flat JSON polled by Home Assistant (`reading_m3`, `reading_liters`, `digital_m3`, `pointer_01/001/0001`, `delta_last_*`, `delta_24h_*`, `flow_rate_lph`, `battery_*`, `power_mode`, `temperature_c`, `confidence`, `last_ocr_status`, `alert_threshold_exceeded`, `freeze_warning`, `sensor_stale`, `last_updated`, `last_seen`) |
| `/api/meter/ingest` | `POST` | Optional | Multipart photo + telemetry upload (`image` ≤ 15 MB; optional form fields `battery_voltage` `0–20`, `battery_percent` `0–100`, `power_mode` ∈ `{unknown, battery, usb_5v}`, `temperature_c` `-50..100`, `skip_ocr`). Supports SQLite-persisted `X-Capture-Id` (`[A-Za-z0-9._:-]{1,128}`). Returns `status` (`ok`, `quarantined`, `ocr_failed_telemetry_saved`, `stored_preview_only`), `reading`, `telemetry`, and `edge_config` |
| `/api/meter/calibration` | `GET` / `POST` | Optional (`POST`) | Read or partially update calibration (`rotate_deg` `0–359`, `center_crop_margin` `0.0–0.35`, `target_max_dim` `256–2048`, `baseline_m3` + `force_baseline`, `daily_threshold_m3`, `max_flow_m3h`, `active_led_indices`, `led_brightness`, `led_color_rgb`, `exposure_ev` `-2.5..2.0`, `wake_interval_minutes` `5–1440`). Setting `baseline_m3` blocks `0.0` or lowering below the current reading unless `force_baseline: true`, and refreshes `latest_processed.jpg` |
| `/api/meter/history?limit=48` | `GET` | No | Recent reading rows (`limit` `1–500`), including quarantined entries, `rejection_reason`, `raw_llm_response`, and `cv_verification` |
| `/api/meter/latest-photo` | `GET` | No | Latest raw `2028×1520` JPEG from the HQ Camera (`Cache-Control: no-store`) |
| `/api/meter/latest-processed` | `GET` | No | Latest upright `1024×1024` preprocessed JPEG (`Cache-Control: no-store`) |
| `/api/meter/quarantined` | `GET` | No | Lists archived raw and processed JPEG filenames from quarantined or failed OCR attempts |
| `/api/meter/quarantined/{filename}` | `GET` | No | Downloads a specific quarantined JPEG |

### Example `curl` Calls

```bash
# Health and Home Assistant payload
curl -s http://<DOCKER_HOST_IP>:8080/health | python3 -m json.tool
curl -s http://<DOCKER_HOST_IP>:8080/api/ha/status | python3 -m json.tool

# Update wake interval to 120 minutes and rotation to 270 deg
curl -s -X POST http://<DOCKER_HOST_IP>:8080/api/meter/calibration \
  -H "Content-Type: application/json" \
  -d '{"wake_interval_minutes": 120, "rotate_deg": 270}'

# Record a verified manual baseline (m3)
curl -s -X POST http://<DOCKER_HOST_IP>:8080/api/meter/calibration \
  -H "Content-Type: application/json" \
  -d '{"baseline_m3": 1334.151}'
```

## SQLite Backups

[scripts/backup_db.py](scripts/backup_db.py) uses SQLite's online `backup()` API (safe while the container runs in WAL mode) and retains the newest 30 backups in `backend/data/backups/`:

```bash
cd backend
docker compose exec aquatrack-backend python scripts/backup_db.py
```

Daily cron example on the Docker host (03:00):
```cron
0 3 * * * cd /path/to/aqua_track/backend && docker compose exec -T aquatrack-backend python scripts/backup_db.py >/dev/null 2>&1
```

## Local Development and Tests

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt PyYAML

# Run full backend + edge test suite from repo root
cd .. && backend/.venv/bin/python -m pytest

# Run backend locally (auto-loads backend/.env)
cd backend && uvicorn app.main:app --host 0.0.0.0 --port 8080
```
