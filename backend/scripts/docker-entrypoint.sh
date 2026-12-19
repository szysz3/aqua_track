#!/bin/sh
set -eu

DATA_DIR="${AQUATRACK_DATA_DIR:-/app/data}"

# Ensure bind-mounted data directories on Linux hosts are writable by non-root `aquatrack` (1000:1000),
# then drop all root privileges before exec'ing uvicorn.
if [ "$(id -u)" = "0" ]; then
    mkdir -p "${DATA_DIR}/images/quarantined" "${DATA_DIR}/backups"
    chown -R aquatrack:aquatrack "${DATA_DIR}"
    exec setpriv --reuid=1000 --regid=1000 --clear-groups -- "$@"
fi

exec "$@"
