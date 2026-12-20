# AquaTrack 2.3 — Battery-Powered Optical Water Meter Reader for Home Assistant

Production end-to-end optical water meter reading system for a **Sensus 820** meter in a dark garage, powered by a **Raspberry Pi Zero 2 W + Raspberry Pi HQ Camera (Arducam M12 Lens) + 16-LED NeoPixel Ring + UUGear Witty Pi 4 L3V7 + 3.7 V 10,000 mAh LiPo**, a **Dockerized Python/FastAPI backend** with **Hybrid CV + Azure AI Foundry (`gpt-6.1-terra`) Vision OCR** (1 L / `0.001 m³` precision), and a **Home Assistant Liquid Glass** dashboard with billing and leak alerts.

---

## Architecture

```text
Dark Garage (Witty Pi 4 L3V7 + 3.7V 10,000 mAh LiPo, V2.3 Edge-On 3D-Printed Enclosure)
┌─────────────────────────────────────────────────────────────────────────┐
│ Raspberry Pi Zero 2 W + HQ Camera (IMX477 / M12 Lens)                   │
│ + 16-LED NeoPixel Ring (WCMCU-2812B-16, GPIO 18 via rpi_ws281x)         │
│ + UUGear Witty Pi 4 L3V7 (I2C 0x08, fw 0x37, PCF85063A RTC, LM75B Temp) │
│                                                                         │
│ 1. Deep sleep (~0.30 mA; 5V boost rail & NeoPixels cut to 0.00 mA)      │
│ 2. RTC wakes Pi (every 3h default) -> reads LiPo V/%, mode & pipe °C    │
│ 3. Lights 6 anti-glare NeoPixels BEFORE ISP start, locks indoor AWB     │
│    & centre-weighted AE (EV -0.4), auto-brackets if clipped/dark        │
│ 4. POST /api/meter/ingest -> Docker Backend (X-Capture-Id + retry)      │
│ 5. Syncs remote wake_interval_minutes -> schedule.wpi, verifies future  │
│    ALARM1, then triple-guarded shutdown (SIGALRM 85s + ExecStopPost)    │
└─────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼ LAN (HTTP Multipart POST)
Docker Host Backend (Python / FastAPI / SQLite WAL, :8080 or AQUATRACK_PORT)
┌─────────────────────────────────────────────────────────────────────────┐
│ 1. Pre-processes raw 2028×1520 photo: 0–359° rotate before crop -> 1:1  │
│    circular-dial crop -> inner-disk neutral WB -> 1024×1024 JPEG Q92    │
│    -> valid-disk autocontrast -> red-pointer chroma boost -> unsharp    │
│ 2. Hybrid OCR (1 L precision: digital_m3 + x0,1 + x0,01 + x0,001):      │
│    - Pure-Pillow CV red-pointer geometry + 10:1 Vernier gear lock       │
│    - Vision LLM (`gpt-6.1-terra`, OpenAI, or DashScope Qwen-VL)         │
│    - Deterministic Vernier phase unwrap + CV/LLM fusion + Pass-2 retry  │
│ 3. Plausibility guard + quarantined snapshot archive (data/images/)     │
│ 4. Serves GET /api/ha/status + Browser setup/focus UI at GET /setup     │
└─────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼ LAN (GET /api/ha/status every 120s)
Home Assistant (Liquid Glass Package + Custom Card + Dedicated Water Tab)
┌─────────────────────────────────────────────────────────────────────────┐
│ - Energy Dashboard (`total_increasing`, m³, zero-spike guarded)         │
│ - Daily & bi-monthly bill utility meters, PLN cost & bill reset script  │
│ - Last processed OCR photo entity (`image.aquatrack_last_ocr_photo`)    │
│ - 24h usage, flow rate, 10 Ah LiPo %, voltage & power mode telemetry    │
│ - Leak, high-usage, low-battery, offline & quarantine mobile alerts     │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Documentation Map

| Component / Guide | Path | What It Covers |
| :--- | :--- | :--- |
| **Docker Backend** | [backend/README.md](backend/README.md) | Docker Compose setup, `.env` tuning, Hybrid CV + Vision LLM pipeline, REST API, SQLite online backups, local dev & tests |
| **Raspberry Pi Edge Client** | [water_meter_reader/README.md](water_meter_reader/README.md) | 1-click remote & local Pi setup, CLI flags, M12 lens focusing, battery go-live checklist, power budget math, maintenance mode & troubleshooting |
| **3D Enclosure (V2.3)** | [hardware/README.md](hardware/README.md) | OpenSCAD V2.3 edge-on 3-tier mount, support-free print plates (`stl_output/`), fasteners, assembly & garage charging workflow |
| **Wiring & Soldering** | [hardware/WIRING.md](hardware/WIRING.md) | 40-pin GPIO map, solderless DuPont hookup onto `12 mm` extender, JST-PH 2.0 LiPo polarity check, CSI ribbon orientation, smoke-test |
| **Home Assistant** | [home_assistant/README.md](home_assistant/README.md) | Liquid Glass package ([configuration.yaml](home_assistant/configuration.yaml)), custom animated & OCR photo cards, Water tab & Energy Dashboard |
| **Contributing, Security & CI** | [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [.github/workflows/ci.yml](.github/workflows/ci.yml) | Dev setup, validation checks, LAN trust model, vulnerability reporting, automated pytest / shell / JS / YAML / Docker CI |

---

## End-to-End Setup & Operations Runbook

### Step 1: Print, Wire & Assemble Hardware (V2.3)
1. Print the **4 support-free (`0%` supports) plates** in [hardware/3d_models/stl_output/](hardware/3d_models/stl_output) (`plate_1_matte_black_shroud.stl`, `plate_2_structural_mount_and_box.stl`, `plate_2b_electronics_lid.stl`, `plate_3_white_diffuser_ring.stl` — all fit `180 × 180 mm+` beds, `~310–355 g` total filament, PETG recommended for Plate 2/2B; regenerate anytime with `./hardware/3d_models/export_plates.sh`). Full slicer settings & fastener BOM are in [hardware/README.md](hardware/README.md#2-ready-to-print-build-plates--slicer-settings-0-supports-fits-180--180-mm).
2. Follow [hardware/WIRING.md](hardware/WIRING.md) for the 3-wire NeoPixel ring hookup (`5V` Pin 2/4 switched rail, `GND` Pin 6/9, `DI` Pin 12 / `GPIO 18`) and CSI ribbon orientation.
3. **CRITICAL:** Verify the `3.7 V 10,000 mAh` LiPo JST-PH 2.0 red (`+`) / black (`-`) polarity against Witty Pi 4 L3V7’s `+`/`-` silkscreen before plugging it in.

### Step 2: Start the Docker Backend
Assign a **static LAN IP (DHCP reservation)** to your Docker host, then run the 1-click backend setup script ([backend/scripts/setup.sh](backend/scripts/setup.sh)):

```bash
./backend/scripts/setup.sh
# Optional flags: --port 8081 --baseline 1334.151 --reconfigure --run-tests
```

Or run manually with Docker Compose:

```bash
cd backend
cp .env.example .env   # fill in OPENAI_API_KEY, LLM_BASE_URL, LLM_MODEL
docker compose up -d --build
curl -s http://localhost:8080/health | python3 -m json.tool
```

> **Important `backend/.env` note:** `LLM_REASONING_EFFORT` defaults to `medium` (which consumes hidden reasoning tokens inside `LLM_MAX_COMPLETION_TOKENS`). Keep `LLM_MAX_COMPLETION_TOKENS=4096` (or set `LLM_REASONING_EFFORT=low` with `2048` to cut latency & LLM cost ~35–40%). Never pair `LLM_REASONING_EFFORT=medium` with a low cap like `1024`, or responses may truncate with empty content.

Open **`http://<DOCKER_HOST_IP>:8080/setup`** to verify live status and set your initial manual meter baseline.

### Step 3: Provision, Focus & Test the Raspberry Pi Zero 2 W

#### Option A: 1-Click Remote Provisioning from Mac / Docker Host (Recommended)
[deploy_to_rpi.sh](water_meter_reader/scripts/deploy_to_rpi.sh) syncs `water_meter_reader/` over SSH (no `git` or `rsync` needed on the Pi), runs [setup_rpi.sh](water_meter_reader/scripts/setup_rpi.sh), auto-reboots if overlays change, and completes Witty Pi + NeoPixel + camera + backend self-tests:

```bash
./water_meter_reader/scripts/deploy_to_rpi.sh <pi_user>@<pi_host>

# Useful flags:
#   --backend-url http://<DOCKER_HOST_IP>:8080   Required if Docker backend is NOT on this Mac
#   --preview          Launch 3s live M12 lens focus loop -> watch http://<DOCKER_HOST_IP>:8080/setup
#   --test-ocr         Run 1 live capture + Hybrid CV/LLM OCR push (--no-shutdown)
#   --enable-service   Install & enable aquatrack-oneshot.service (keeps maintenance mode active)
#   --sync-only        Push code changes to the Pi without re-running provisioning
#   --allow-no-wittypi Bench test without the Witty Pi 4 L3V7 HAT attached
```

#### Option B: Run Directly on the Raspberry Pi
```bash
cd ~/aqua_track/water_meter_reader
./scripts/setup_rpi.sh --backend-url http://<DOCKER_HOST_IP>:8080
```

#### Focus & Verify on Bench (While in Maintenance Mode)
```bash
# 1. Stream focus frames every 3s (skip_ocr=true) while adjusting the M12 lens in /setup
sudo ~/aqua_track/water_meter_reader/aqua_env/bin/python ~/aqua_track/water_meter_reader/capture_and_push.py --preview-loop

# 2. Test 1 full OCR + telemetry push without shutting down
sudo ~/aqua_track/water_meter_reader/aqua_env/bin/python ~/aqua_track/water_meter_reader/capture_and_push.py --no-shutdown
```

### Step 4: Switch RPi to Autonomous Battery Production Mode

1. **Charge the 10,000 mAh LiPo to 100%** via Witty Pi’s USB-C port (green/`FULL` LED), then **unplug USB-C**.
2. **Sync, verify & enable the one-shot systemd service** (single command from Mac/host):
   ```bash
   ./water_meter_reader/scripts/deploy_to_rpi.sh <pi_user>@<pi_host> \
     --backend-url http://<DOCKER_HOST_IP>:8080 \
     --enable-service
   ```
   Confirm the `--self-test` output reports `fw=0x37`, **`mode=battery`**, valid LiPo `V` & `%`, **`ALARM1_armed=True`**, `NeoPixel ring: OK`, `Camera driver: OK`, and `Backend /health: OK`.
3. **Exit maintenance mode & power off into the RTC wake loop** (on the Pi):
   ```bash
   sudo rm -f /tmp/aquatrack_maintenance /boot/firmware/aquatrack_maintenance /boot/aquatrack_maintenance
   sudo shutdown -h now
   ```
4. **Verify one full sleep → wake → halt cycle:**
   - ~15–20 s after halt, **all Pi & Witty Pi LEDs must turn completely dark** (5V boost rail cut).
   - On the next scheduled wake (default 3h; or temporarily set `wake_interval_minutes=10` in `/setup` to test quickly, then restore `180`), confirm in Home Assistant that `sensor.aquatrack_power_mode` flips to **`battery`**, `sensor.aquatrack_battery_level` shows `%`, the reading updates, and the Pi halts + cuts 5V ~30–40 s later.

> **Re-entering Maintenance Mode Later (microSD card preferred):** Halt the Pi (all LEDs dark), move the microSD card to your computer, create an empty `aquatrack_maintenance` file at the root of the `bootfs` partition (`/boot/firmware/aquatrack_maintenance`), eject and reinsert it, then short-tap the Witty Pi button to boot (USB-C alone does not auto-boot because `REG 22 = 0`). Placing the flag on the SD card avoids racing `capture_and_push.py`, which checks maintenance flags once at startup. See full steps (including Witty Pi reset tip) in [water_meter_reader/README.md](water_meter_reader/README.md#entering--exiting-maintenance-mode).

### Step 5: Connect Home Assistant
Follow [home_assistant/README.md](home_assistant/README.md):
1. Copy [home_assistant/configuration.yaml](home_assistant/configuration.yaml) → `/config/packages/aquatrack.yaml`, update `notify.your_phone` to your HA notify target, and add `aquatrack_status_url` + `aquatrack_calibration_url` to `/config/secrets.yaml`.
2. Copy [home_assistant/www/aquatrack-water-card.js](home_assistant/www/aquatrack-water-card.js) → `/config/www/aquatrack-water-card.js`, register `/local/aquatrack-water-card.js?v=3` as a JS Module resource, and import [home_assistant/dashboards/aquatrack-water-tab.yaml](home_assistant/dashboards/aquatrack-water-tab.yaml).
3. Add `sensor.aquatrack_water_meter_total` to **Settings → Dashboards → Energy → Water Consumption** (with `input_number.aquatrack_water_tariff` or a static rate).

---

## REST API Reference

Base URL: `http://<DOCKER_HOST_IP>:8080` *(or custom `AQUATRACK_PORT`)*.

**Optional Write Auth:** When `AQUATRACK_API_KEY` is set in `backend/.env`, `POST /api/meter/ingest` and `POST /api/meter/calibration` require either `X-API-Key: <token>` or `Authorization: Bearer <token>`. Read endpoints remain open on the LAN.

| Endpoint | Method | Auth | Purpose |
| :--- | :---: | :---: | :--- |
| `/health` | `GET` | No | Healthcheck, active `llm_model`, `llm_endpoint_host`, `has_api_key`, `auth_enabled`, `quarantined_count` |
| `/setup` | `GET` | No | Browser UI for live M12 focus preview (3s refresh), telemetry, calibration, and manual baseline entry |
| `/api/ha/status` | `GET` | No | Flat JSON polled by Home Assistant (`reading_m3`, `reading_liters`, `digital_m3`, `pointer_01/001/0001`, `delta_last_*`, `delta_24h_*`, `flow_rate_lph`, `battery_*`, `power_mode`, `temperature_c`, `confidence`, `last_ocr_status`, `leak_detected`, `alert_threshold_exceeded`, `freeze_warning`, `sensor_stale`, `last_updated`, `last_seen`) |
| `/api/meter/ingest` | `POST` | Optional | Multipart photo + telemetry upload from Pi (`image` file ≤ 15 MB, plus optional form fields `battery_voltage` `0–20`, `battery_percent` `0–100`, `power_mode` ∈ `{unknown, battery, usb_5v}`, `temperature_c` `-50..100`, `skip_ocr`). Supports `X-Capture-Id` (`[A-Za-z0-9._:-]{1,128}`) persisted in SQLite for restart-safe idempotent retry deduplication. Returns `status` (`ok`, `quarantined`, `ocr_failed_telemetry_saved`, `stored_preview_only`), `reading`, `telemetry`, and `edge_config` (synced back to Pi) |
| `/api/meter/calibration` | `GET` | No | Current calibration JSON (`rotate_deg`, `center_crop_margin`, `target_max_dim`, `baseline_m3`, `daily_threshold_m3`, `continuous_leak_lph`, `max_flow_m3h`, `active_led_indices`, `led_brightness`, `led_color_rgb`, `exposure_ev`, `wake_interval_minutes`) |
| `/api/meter/calibration` | `POST` | Optional | Partial JSON update of any calibration fields above; setting `baseline_m3` inserts a `manual` accepted reading (blocks `0.0` or lowering below current reading unless `force_baseline: true`). Immediately regenerates `latest_processed.jpg` |
| `/api/meter/history?limit=48` | `GET` | No | Recent reading rows (`limit` `1–500`), including quarantined entries, `rejection_reason`, `raw_llm_response`, and `cv_verification` JSON |
| `/api/meter/latest-photo` | `GET` | No | Latest raw JPEG (`2028×1520`) from the HQ Camera (`Cache-Control: no-store`) |
| `/api/meter/latest-processed` | `GET` | No | Latest pre-processed `1024×1024` upright JPEG sent to CV + Vision LLM (`Cache-Control: no-store`) |
| `/api/meter/quarantined` | `GET` | No | Lists archived raw + processed snapshot filenames from quarantined or failed OCR attempts |
| `/api/meter/quarantined/{filename}` | `GET` | No | Downloads a specific quarantined JPEG for glare/focus inspection |

### Quick `curl` Examples

```bash
# Check health & HA telemetry payload
curl -s http://<DOCKER_HOST_IP>:8080/health | python3 -m json.tool
curl -s http://<DOCKER_HOST_IP>:8080/api/ha/status | python3 -m json.tool

# Update wake interval to 120 minutes and rotation to 270°
curl -s -X POST http://<DOCKER_HOST_IP>:8080/api/meter/calibration \
  -H "Content-Type: application/json" \
  -d '{"wake_interval_minutes": 120, "rotate_deg": 270}'

# Set a verified manual baseline (m³)
curl -s -X POST http://<DOCKER_HOST_IP>:8080/api/meter/calibration \
  -H "Content-Type: application/json" \
  -d '{"baseline_m3": 1334.151}'
```

---

## Security & LAN Trust Model

AquaTrack is built for a **trusted private home LAN** — **do not expose port `8080` directly to the public internet**.
- **Optional write authentication:** Setting `AQUATRACK_API_KEY` protects `POST /api/meter/ingest` and `POST /api/meter/calibration` (`X-API-Key` or `Authorization: Bearer`). Read endpoints (`/health`, `/setup`, `/api/ha/status`, `/api/meter/history`, `/api/meter/latest-*`, `/api/meter/quarantined*`) remain open on the LAN by design; use a VPN or authenticating HTTPS reverse proxy for remote access.
- **Home Assistant `verify_ssl`:** `image.aquatrack_last_ocr_photo` defaults to `verify_ssl: false` for plain LAN HTTP/self-signed certs; flip to `true` behind a trusted TLS certificate.
- **Witty Pi 4 installer:** `setup_rpi.sh` downloads and runs UUGear's unpinned `WittyPi4/install.sh` as `root` if `~/wittypi` is missing. Install Witty Pi manually first and pass `--skip-wittypi-install` if you prefer inspecting it beforehand.
- **CLI secrets:** In `backend/scripts/setup.sh`, prefer interactive prompts or editing `backend/.env` over passing `--llm-api-key` / `--api-key` on the command line (visible in `ps`). See [SECURITY.md](SECURITY.md) for details.

---

## Development, Testing & Backups

```bash
# Install dev/test dependencies
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt PyYAML

# Run full unit test suite from repo root (configured via pyproject.toml)
cd ..
backend/.venv/bin/python -m pytest

# Quick syntax checks matching .github/workflows/ci.yml
bash -n backend/scripts/setup.sh backend/scripts/docker-entrypoint.sh water_meter_reader/scripts/*.sh hardware/3d_models/export_plates.sh
node --check home_assistant/www/aquatrack-water-card.js

# Run backend locally without Docker (auto-loads backend/.env)
cd backend && uvicorn app.main:app --host 0.0.0.0 --port 8080

# Safe online SQLite backup while Docker container is running (retains 30 copies in backend/data/backups/)
docker compose exec aquatrack-backend python scripts/backup_db.py
```

Recommended daily Docker-host cron backup (03:00):
```cron
0 3 * * * cd /path/to/aqua_track/backend && docker compose exec -T aquatrack-backend python scripts/backup_db.py >/dev/null 2>&1
```

---

## Operating Cost & Battery Runtime Summary

### Azure AI Foundry (`gpt-6.1-terra`) LLM Cost Estimate
- **List pricing (short context, per 1M tokens):**
  - Global Standard: `$1.00` input / `$5.00` output (includes hidden reasoning tokens)
  - Data Zone EU: `$1.20` input / `$6.00` output
- **Per-call footprint:** ~1,950 input tokens (~1,030 prompt + ~765–1,100 image tokens for `1024×1024` `detail: "high"`) and ~350 (`low` reasoning) to ~800 (`medium` reasoning) output tokens (~`$0.0037–$0.0071` per call).

| Wake Schedule | Readings / 24h | Typical `medium` Reasoning (24h, Global / EU) | Typical `medium` Reasoning (30d, Global / EU) | Realistic 10 Ah LiPo Life* |
| :--- | :---: | :---: | :---: | :---: |
| **Every 6 hours** | 4 | `$0.024` / `$0.029` (~0.10–0.12 PLN) | `$0.71` / `$0.86` (~3.0–3.6 PLN) | ~11–13 months |
| **Every 4 hours** | 6 | `$0.036` / `$0.043` (~0.15–0.18 PLN) | `$1.07` / `$1.29` (~4.4–5.3 PLN) | ~8–10 months |
| **Every 3 hours (default)** | 8 | **`$0.048` / `$0.057`** (~0.20–0.24 PLN) | **`$1.43` / `$1.71`** (~5.9–7.1 PLN) | **~7.5–9 months** |
| **Every 2 hours** | 12 | `$0.071` / `$0.086` (~0.30–0.36 PLN) | `$2.14` / `$2.57` (~8.9–10.7 PLN) | ~6–7.5 months |
| **Every 1 hour** | 24 | `$0.143` / `$0.171` (~0.59–0.71 PLN) | `$4.28` / `$5.14` (~17.8–21.3 PLN) | ~3.5–4.5 months |

*\*Switching to `LLM_REASONING_EFFORT=low` with `LLM_MAX_COMPLETION_TOKENS=2048` lowers 3h costs to ~`$0.030–$0.036`/day (~3.7–4.4 PLN/month). Add ~15–20% headroom if glare/disagreements trigger Pass-2 verification retries. See [Battery Runtime & Power Budget](water_meter_reader/README.md#battery-runtime--power-budget) for the full power budget breakdown.*
