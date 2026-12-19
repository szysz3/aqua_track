# Contributing to AquaTrack

Thanks for helping improve AquaTrack!

## Development Setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt PyYAML
```

Run the full suite from the repository root (configured via [pyproject.toml](pyproject.toml)):

```bash
backend/.venv/bin/python -m pytest
```

## Quick Validation Checks

```bash
bash -n backend/scripts/setup.sh backend/scripts/docker-entrypoint.sh water_meter_reader/scripts/*.sh hardware/3d_models/export_plates.sh
node --check home_assistant/www/aquatrack-water-card.js
docker build -t aquatrack-backend:dev backend
```

GitHub Actions ([.github/workflows/ci.yml](.github/workflows/ci.yml)) also validates all `home_assistant/**/*.yaml` files with a safe loader registering `!secret`, `!include`, and `!include_dir_named`, and runs `shellcheck -S error` when available.

## Repository Conventions

- **Never commit secrets or live state**: Keep `backend/.env`, `home_assistant/secrets.yaml`, `*.db*`, captured JPEGs, and `edge_config.json` out of git.
- **Keep docs synchronized**: Update the relevant `README.md` whenever changing env vars, API contracts, safety guards, or hardware dimensions.
- **Preserve core invariants**:
  - Never emit `0.0` for uninitialized `reading_m3` (would spike Home Assistant `total_increasing`).
  - Keep `capture_and_push.py` maintenance flags and future-`ALARM1` verification intact so autonomous Pis cannot strand offline or drain the LiPo.
  - Keep `backend/app/image_processing.py` and `backend/app/pointer_cv.py` pure-Pillow (avoid heavy native dependencies like OpenCV unless discussed first).
- **Hardware STLs**: When modifying `hardware/3d_models/sensus820_aquatrack_mount.scad`, regenerate plates with `./hardware/3d_models/export_plates.sh`. For large binary iterations going forward, prefer attaching versioned STLs to **GitHub Releases** instead of churning binary blobs in git history.
- **Pull Requests**: Include a concise summary, list the checks you ran, and add unit tests in `backend/tests/` or `water_meter_reader/tests/` for behavior changes or bug fixes.
