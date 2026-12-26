# Contributing to AquaTrack

## Development Setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt PyYAML
```

Run the full backend and edge test suite from the repository root (configured in [pyproject.toml](pyproject.toml)):

```bash
backend/.venv/bin/python -m pytest
```

## Validation Checks

```bash
bash -n backend/scripts/setup.sh backend/scripts/docker-entrypoint.sh water_meter_reader/scripts/*.sh hardware/3d_models/export_plates.sh
node --check home_assistant/www/aquatrack-water-card.js
docker build -t aquatrack-backend:dev backend
```

GitHub Actions ([.github/workflows/ci.yml](.github/workflows/ci.yml)) also validates all `home_assistant/**/*.yaml` files with `!secret`, `!include`, and `!include_dir_named` tags and runs `shellcheck -S error`.

## Conventions

- **No secrets or live state in git**: Keep `backend/.env`, `home_assistant/secrets.yaml`, `*.db*`, captured JPEGs, and `edge_config.json` untracked.
- **Keep docs synchronized**: Update the relevant `README.md` and the project site (`docs/index.html`) whenever changing env vars, API contracts, safety guards, or hardware dimensions.
- **Preserve core invariants**:
  - Never emit `0.0` for uninitialized `reading_m3` (prevents Home Assistant `total_increasing` spikes).
  - Keep `capture_and_push.py` maintenance flags and future-`ALARM1` verification intact.
  - Keep `backend/app/image_processing.py` and `backend/app/pointer_cv.py` pure-Pillow (avoid heavy native dependencies like OpenCV unless discussed first).
- **Hardware STLs**: Regenerate STLs with `./hardware/3d_models/export_plates.sh` when editing `sensus820_aquatrack_mount.scad`. Prefer GitHub Releases for large future binary revisions rather than churning STL blobs in git history.
- **Pull Requests**: Include a concise summary, list the validation checks run, and add unit tests under `backend/tests/` or `water_meter_reader/tests/` for behavior changes or fixes.
