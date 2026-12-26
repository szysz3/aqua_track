# AquaTrack

[![CI](https://github.com/szysz3/aqua_track/actions/workflows/ci.yml/badge.svg)](https://github.com/szysz3/aqua_track/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/szysz3/aqua_track)](https://github.com/szysz3/aqua_track/releases)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE)

Battery-powered optical water meter reader for Home Assistant, built for a **Sensus 820** mechanical meter in an unpowered garage. A Raspberry Pi Zero 2 W wakes on an RTC schedule, illuminates the dial with an anti-glare LED subset, captures a photo, and uploads it with battery telemetry to a Dockerized FastAPI backend that combines deterministic Pillow pointer detection with a Vision LLM to read the meter to **1 L (`0.001 m³`)** precision.

**Project site:** [szysz3.github.io/aqua_track](https://szysz3.github.io/aqua_track/)

| Mounted on the meter | Cover off |
| :---: | :---: |
| ![White 3D-printed AquaTrack reader clamped onto a water meter between the pipes](docs/images/mounted-on-meter.jpg) | ![Mounted reader with the cover off, showing the Witty Pi 4 L3V7 stacked on a Raspberry Pi Zero 2 W](docs/images/electronics-open.jpg) |

Every reading, the photo it came from, and the running cost end up in Home Assistant:

![AquaTrack Home Assistant Water dashboard showing meter reading, billing, battery telemetry, and processed Sensus 820 OCR capture](docs/images/ha-dashboard.jpg)

## Scope and Compatibility

- **Target meter**: Sensus 820 (`84.8 mm` barrel OD, 5-digit `m³` roller + `x0,1`, `x0,01`, `x0,001` red analog sub-dials).
- **Adapting to another meter**: Requires adjusting the bezel/cone parameters in [sensus820_aquatrack_mount.scad](hardware/3d_models/sensus820_aquatrack_mount.scad), the sub-dial geometry constants in [pointer_cv.py](backend/app/pointer_cv.py), and the prompt in [vision_ocr.py](backend/app/vision_ocr.py).
- **Vision LLM providers**: Works with any OpenAI-compatible chat/completions vision endpoint (default: Azure AI Foundry `gpt-6.1-terra`; also tested with OpenAI and DashScope Qwen-VL).

## The Build

| Printed parts | LED ring and lens | Side profile |
| :---: | :---: | :---: |
| ![Five printed parts: shroud tube, electronics box, lid frame, Pi hood, and Pi carrier plate](docs/images/printed-parts.jpg) | ![View into the shroud from the meter side: camera lens in the center, surrounded by the diffused 16-LED ring](docs/images/led-ring-and-lens.jpg) | ![Side view of the assembled reader: shroud, electronics box, and vented Pi hood](docs/images/side-profile.jpg) |

The unit in the photos is printed entirely in white. Matte black is still recommended for the shroud because it reflects less light onto the dial. More photos, print settings, and assembly steps are in [hardware/README.md](hardware/README.md).

## Hardware BOM

| Component | Specification |
| :--- | :--- |
| Compute | Raspberry Pi Zero 2 W (with 2×20 male header) |
| Power & RTC HAT | UUGear Witty Pi 4 L3V7 (`I2C 0x08`, `fw 0x37`, PCF85063A RTC, LM75B temp) |
| Header extender | 2×20 extra-long gold-pin stacking header (`12 mm` pins) |
| Battery | 3.7 V 10,000 mAh 1S LiPo (`~113 × 62 × 11 mm`, JST-PH 2.0) |
| Camera & lens | Raspberry Pi HQ Camera V1.0 (IMX477, tripod mount removed) + Arducam `LN033` (`M23356H09`) `3.56 mm` M12 lens + `150 mm` Pi Zero CSI ribbon |
| Lighting | 68 mm 16-LED WS2812B NeoPixel ring (`WCMCU-2812B-16`) + 3× female DuPont leads |
| Enclosure & hardware | 4 support-free 3D-printed plates (`~305–350 g` matte-black + PETG + white filament), M2 / M2.5 / M3 bolts & hex nuts — see [hardware/README.md](hardware/README.md) |

## Architecture

![AquaTrack system architecture showing the battery-powered Raspberry Pi edge node, Docker FastAPI backend, external Vision LLM API over HTTPS, and Home Assistant on a private LAN](docs/images/architecture.svg)

- **Edge ([edge guide](water_meter_reader/README.md))**: Sleeps at `~0.30 mA` with the 5V rail cut, wakes on RTC (`3 h` default) to capture and upload with `X-Capture-Id` retry idempotency, syncs its remote wake schedule, verifies a future `ALARM1`, and halts under watchdog guards.
- **Backend ([backend guide](backend/README.md))**: Dockerized FastAPI + SQLite WAL (`:8080`) running pure-Pillow dial preprocessing, hybrid CV + Vision LLM OCR, plausibility quarantine, and the browser `/setup` focus and calibration UI.
- **Home Assistant ([HA guide](home_assistant/README.md))**: Polls `/api/ha/status` every `120 s` for a zero-guarded `total_increasing` Energy Dashboard meter, daily/billing utility meters, the latest OCR photo, and high-usage, battery, offline, and quarantine alerts.

![AquaTrack hybrid OCR and safety pipeline from circular dial preprocessing through parallel Pillow red-pointer CV and Vision LLM reading, 10:1 Vernier reconciliation, Pass-2 retry, and plausibility quarantine](docs/images/ocr-pipeline.svg)

## Component Guides

| Component | Documentation | Contents |
| :--- | :--- | :--- |
| Backend | [backend/README.md](backend/README.md) | Docker Compose setup, `.env` tuning, Hybrid CV + LLM pipeline, full REST API reference, SQLite backups |
| Raspberry Pi Edge Client | [water_meter_reader/README.md](water_meter_reader/README.md) | Remote/local provisioning, CLI flags, M12 lens focusing, battery go-live, maintenance mode, troubleshooting, power budget |
| 3D Enclosure | [hardware/README.md](hardware/README.md) | OpenSCAD source, 4 support-free STL plates, slicer settings, fasteners, assembly, closed-case USB-C charging |
| Wiring | [hardware/WIRING.md](hardware/WIRING.md) | Wiring schematic, 40-pin GPIO map, LED soldering, LiPo JST-PH 2.0 polarity check, CSI orientation, smoke tests |
| Home Assistant | [home_assistant/README.md](home_assistant/README.md) | Drop-in package, custom Lovelace cards, Water dashboard view, Energy Dashboard integration |
| Contributing & Security | [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) | Dev setup, CI checks, LAN trust model, vulnerability reporting |

## Quick Start

Clone the repository on your workstation or Docker host:

```bash
git clone https://github.com/szysz3/aqua_track.git && cd aqua_track
```

1. **Print and wire the hardware**
   Print the 4 support-free build plates (`plate_*.stl` in [hardware/3d_models/stl_output/](hardware/3d_models/stl_output), fits `180 × 180 mm+` beds) and wire the LED ring to Pin 2 (`5V` switched rail), Pin 6 (`GND`), and Pin 12 (`GPIO 18`). Follow [hardware/README.md](hardware/README.md) and [hardware/WIRING.md](hardware/WIRING.md).
   > **Polarity warning:** Verify red (`+`) / black (`-`) polarity on the LiPo JST-PH 2.0 plug against Witty Pi 4 L3V7's silkscreen before plugging it in.

2. **Start the Docker backend**
   Assign a static LAN IP (DHCP reservation) to the Docker host and run:
   ```bash
   ./backend/scripts/setup.sh
   ```
   Or configure `backend/.env` manually from [backend/.env.example](backend/.env.example) and run `cd backend && docker compose up -d --build`. Open `http://<DOCKER_HOST_IP>:8080/setup` to verify health and enter your initial manual meter baseline. See [backend/README.md](backend/README.md).

3. **Provision and focus the Raspberry Pi**
   From your workstation/Docker host over SSH (no `git` or `rsync` needed on the Pi):
   ```bash
   ./water_meter_reader/scripts/deploy_to_rpi.sh <pi_user>@<pi_host> --backend-url http://<DOCKER_HOST_IP>:8080
   ```
   Re-run `deploy_to_rpi.sh` with `--preview` to focus the M12 lens live in `/setup`, then with `--test-ocr` to verify one full capture and OCR push without shutting down. See [water_meter_reader/README.md](water_meter_reader/README.md).

4. **Switch to autonomous battery mode**
   Charge the LiPo to 100%, unplug USB-C, run `deploy_to_rpi.sh` with `--enable-service` (confirming `--self-test` reports `mode=battery` and `ALARM1_armed=True`), then exit maintenance mode on the Pi:
   ```bash
   sudo ~/aqua_track/water_meter_reader/aqua_env/bin/python ~/aqua_track/water_meter_reader/capture_and_push.py --ensure-alarm \
     && sudo rm -f /tmp/aquatrack_maintenance /boot/firmware/aquatrack_maintenance /boot/aquatrack_maintenance \
     && sudo shutdown -h now
   ```
   `--ensure-alarm` stops the command if no future wakeup is armed; shutting down without one would leave the Pi off.
   To re-enter maintenance mode later without racing startup shutdown, place an empty `aquatrack_maintenance` file on the microSD `bootfs` partition before booting. Full procedure: [water_meter_reader/README.md#maintenance-mode](water_meter_reader/README.md#maintenance-mode).

5. **Connect Home Assistant**
   Install [home_assistant/configuration.yaml](home_assistant/configuration.yaml) as `/config/packages/aquatrack.yaml`, add your backend URLs to `secrets.yaml`, install [home_assistant/www/aquatrack-water-card.js](home_assistant/www/aquatrack-water-card.js), and add `sensor.aquatrack_water_meter_total` to the Energy Dashboard. See [home_assistant/README.md](home_assistant/README.md).

## Operating Profile

Example Vision LLM cost (Azure AI Foundry `gpt-6.1-terra` list rates: `$1.00/$5.00` per 1M input/output tokens Global Standard, `$1.20/$6.00` EU Data Zone; ~1,950 input and ~800 output tokens at `medium` reasoning; other providers such as OpenAI or DashScope Qwen-VL only require changing `LLM_BASE_URL` and `LLM_MODEL` in `backend/.env`) and field-adjusted 10 Ah LiPo runtime (85% usable capacity at 5–15 °C; details in [water_meter_reader/README.md#power-budget](water_meter_reader/README.md#power-budget)):

| Wake Interval | Captures / Day | LLM Cost / Day (Global / EU) | LLM Cost / 30d (Global / EU) | Est. 10 Ah LiPo Life |
| :--- | :---: | :---: | :---: | :---: |
| 6 hours | 4 | `$0.024` / `$0.029` | `$0.71` / `$0.86` | ~11–13 months |
| 4 hours | 6 | `$0.036` / `$0.043` | `$1.07` / `$1.29` | ~8–10 months |
| **3 hours (default)** | **8** | **`$0.048` / `$0.057`** | **`$1.43` / `$1.71`** | **~7.5–9 months** |
| 2 hours | 12 | `$0.071` / `$0.086` | `$2.14` / `$2.57` | ~6–7.5 months |
| 1 hour | 24 | `$0.143` / `$0.171` | `$4.28` / `$5.14` | ~3.5–4.5 months |

Setting `LLM_REASONING_EFFORT=low` with `LLM_MAX_COMPLETION_TOKENS=2048` lowers 3-hour LLM costs by ~35–40% (`~$0.030–$0.036`/day). Add ~15–20% headroom if glare triggers Pass-2 verification retries.

## Security

AquaTrack is built for a **trusted private LAN** — do not expose port `8080` directly to the internet.
- Optional `AQUATRACK_API_KEY` protects mutating endpoints (`POST /api/meter/ingest`, `POST /api/meter/calibration`). Read endpoints remain open on the LAN; use a VPN or authenticating HTTPS reverse proxy for remote access.
- Credentials live only in gitignored `backend/.env` (and `/etc/aquatrack/env` `0600` on the Pi) and are redacted from backend logs and stored OCR errors.
- See [SECURITY.md](SECURITY.md) for the full trust model and vulnerability reporting instructions.

## Development and Testing

```bash
# Install dev dependencies
cd backend && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt PyYAML

# Run unit tests (backend + edge client via root pyproject.toml)
cd .. && backend/.venv/bin/python -m pytest

# Syntax checks (matches .github/workflows/ci.yml)
bash -n backend/scripts/setup.sh backend/scripts/docker-entrypoint.sh water_meter_reader/scripts/*.sh hardware/3d_models/export_plates.sh
node --check home_assistant/www/aquatrack-water-card.js
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for full CI validation steps and repository conventions.

## License

GNU General Public License v3.0 (GPL-3.0) — see [LICENSE](LICENSE).

AquaTrack is an independent project, not affiliated with or endorsed by Sensus, Raspberry Pi, or UUGear. Product names belong to their owners. If your water utility owns the meter, check its rules before attaching anything to it.
