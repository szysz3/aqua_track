#!/usr/bin/env python3
"""
Safe online SQLite backup for AquaTrack (safe while Docker container is running in WAL mode).

Uses Python's `sqlite3.Connection.backup()` API rather than raw file copy so WAL frames
are flushed consistently into a standalone backup file, then prunes backups older than
`--keep` copies.

Usage (from host or inside Docker):
  docker compose exec aquatrack-backend python scripts/backup_db.py
  python scripts/backup_db.py --db-path ./data/aquatrack.db --backup-dir ./data/backups --keep 30
"""

import argparse
import os
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path


def _drop_to_db_owner_if_root(db_path: Path) -> None:
    """
    If invoked as root inside Docker (`docker compose exec ...`) against a SQLite DB owned by
    non-root user `aquatrack` (uid 1000), drops to that UID/GID so SQLite WAL/SHM and backup
    files are never created with root ownership.
    """
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        st = db_path.stat()
        if st.st_uid != 0:
            os.setgid(st.st_gid)
            os.setuid(st.st_uid)


def backup_sqlite(db_path: Path, backup_dir: Path, keep: int = 30) -> Path:
    if not db_path.is_file():
        raise FileNotFoundError(f"SQLite database not found: {db_path}")

    _drop_to_db_owner_if_root(db_path)
    backup_dir.mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc)
    ts = now.strftime("%Y%m%dT%H%M%SZ")
    dest = backup_dir / f"aquatrack_{ts}.db"
    if dest.exists():
        ts = now.strftime("%Y%m%dT%H%M%S_%fZ")
        dest = backup_dir / f"aquatrack_{ts}.db"

    fd, tmp_name = tempfile.mkstemp(
        dir=str(backup_dir),
        prefix=".aquatrack_backup_",
        suffix=".tmp",
    )
    os.close(fd)
    tmp_path = Path(tmp_name)

    src_conn = sqlite3.connect(str(db_path), timeout=15.0)
    dst_conn = sqlite3.connect(str(tmp_path))
    try:
        src_conn.backup(dst_conn)
    except Exception:
        dst_conn.close()
        src_conn.close()
        try:
            tmp_path.unlink()
        except OSError:
            pass
        raise
    else:
        dst_conn.close()
        src_conn.close()
        os.replace(tmp_path, dest)

    existing = sorted(
        (p for p in backup_dir.iterdir() if p.is_file() and p.name.startswith("aquatrack_") and p.suffix == ".db"),
        key=lambda p: p.name,
        reverse=True,
    )
    for stale in existing[max(1, int(keep)):]:
        try:
            stale.unlink()
        except OSError:
            pass

    return dest


def main() -> None:
    default_data_dir = Path(os.getenv("AQUATRACK_DATA_DIR", "./data"))
    parser = argparse.ArgumentParser(description="Safe online SQLite backup for AquaTrack")
    parser.add_argument("--db-path", type=Path, default=default_data_dir / "aquatrack.db")
    parser.add_argument("--backup-dir", type=Path, default=default_data_dir / "backups")
    parser.add_argument("--keep", type=int, default=30, help="Number of recent backups to retain (default: 30)")
    args = parser.parse_args()

    out = backup_sqlite(args.db_path, args.backup_dir, keep=args.keep)
    print(f"Backup created: {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
