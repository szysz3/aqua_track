# Security Policy

## Scope & Deployment Model

AquaTrack is designed to run on a **trusted private home LAN** (Raspberry Pi Zero 2 W → Docker host → Home Assistant).

Important security boundaries:
- **Do not expose the backend port (`8080` / `AQUATRACK_PORT`) directly to the public internet.**
- Enabling `AQUATRACK_API_KEY` protects mutating endpoints (`POST /api/meter/ingest` and `POST /api/meter/calibration`). Read endpoints (`/health`, `/setup`, `/api/ha/status`, `/api/meter/history`, `/api/meter/latest-*`, `/api/meter/quarantined*`) remain open on the LAN by design so Home Assistant and the browser `/setup` UI can poll them without extra headers. If you need remote access, place the backend behind a VPN (e.g. WireGuard / Tailscale) or an authenticating HTTPS reverse proxy.
- **Vision LLM credentials** live only in `backend/.env` (gitignored and excluded from the Docker build context) and are redacted from runtime logs and stored OCR error fields. Never commit `backend/.env`.
- **CLI secret hygiene**: When running `backend/scripts/setup.sh`, prefer interactive prompts or editing `backend/.env` directly rather than passing `--llm-api-key` or `--api-key` on the command line (which can appear in process listings). Remote Pi provisioning (`deploy_to_rpi.sh`) transfers `AQUATRACK_API_KEY` via a `0600` temp file and stores it in `/etc/aquatrack/env` (`root:root`, `0600`).
- **Home Assistant image proxy**: `image.aquatrack_last_ocr_photo` defaults to `verify_ssl: false` for plain LAN HTTP or self-signed certificates. Set `verify_ssl: true` if your backend sits behind a publicly trusted TLS certificate.
- **Third-party installer script**: `water_meter_reader/scripts/setup_rpi.sh` downloads and executes UUGear's Witty Pi 4 installer (`https://www.uugear.com/repo/WittyPi4/install.sh`) as `root` when `~/wittypi` is missing. Review it first or install Witty Pi manually and pass `--skip-wittypi-install`.

## Reporting a Vulnerability

Please report security issues privately through GitHub's **Private Vulnerability Reporting** ("Report a vulnerability" under the **Security** tab) rather than opening a public issue. Include:
- Affected component and version/commit
- Steps to reproduce or proof of concept
- Potential impact and any suggested remediation

We will acknowledge reports as quickly as possible and coordinate a fix before public disclosure.
