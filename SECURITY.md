# Security Policy

## Scope and Deployment Model

AquaTrack is built for a **trusted private LAN** (Raspberry Pi Zero 2 W → Docker host → Home Assistant).

- **Do not expose port `8080` (`AQUATRACK_PORT`) directly to the public internet.**
- **Optional write authentication**: Setting `AQUATRACK_API_KEY` protects mutating endpoints (`POST /api/meter/ingest`, `POST /api/meter/calibration`). Read endpoints (`/health`, `/setup`, `/api/ha/status`, `/api/meter/history`, `/api/meter/latest-*`, `/api/meter/quarantined*`) remain open on the LAN so Home Assistant and `/setup` can poll them directly. Use a VPN (WireGuard / Tailscale) or an authenticating HTTPS reverse proxy for remote access.
- **Vision LLM credentials**: Stored only in gitignored `backend/.env` (excluded from Docker builds) and redacted from backend logs and stored OCR error fields.
- **CLI secret hygiene**: In `backend/scripts/setup.sh`, prefer interactive prompts or editing `backend/.env` over passing `--llm-api-key` or `--api-key` in CLI arguments (visible in `ps`). Remote Pi provisioning (`deploy_to_rpi.sh`) transfers `AQUATRACK_API_KEY` via a `0600` temp file into `/etc/aquatrack/env` (`root:root`, `0600`).
- **Home Assistant TLS verification**: `image.aquatrack_last_ocr_photo` defaults to `verify_ssl: false` for plain LAN HTTP or self-signed certificates. Set `verify_ssl: true` behind a trusted TLS certificate.
- **Third-party Witty Pi installer**: `water_meter_reader/scripts/setup_rpi.sh` downloads and runs UUGear's unpinned `https://www.uugear.com/repo/WittyPi4/install.sh` as `root` when `~/wittypi` is absent. Inspect/install it manually first and pass `--skip-wittypi-install` if preferred.

## Reporting a Vulnerability

Report security issues privately via GitHub **Private Vulnerability Reporting** ("Report a vulnerability" in the **Security** tab) rather than opening a public issue. Include the affected component/commit, reproduction steps, impact, and any suggested remediation.
