import json
import math
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Generator, Iterable, List, Optional, Tuple

_INCORRECT_API_KEY_RE = re.compile(
    r"(Incorrect API key provided:\s*)([^\s\"',}]+)",
    re.IGNORECASE,
)
_SK_KEY_RE = re.compile(r"\bsk-[A-Za-z0-9_*\-]{6,}\b")
_AUTH_HEADER_KEY_RE = re.compile(
    r"((?:Bearer\s+|api-key[\"':=\s]+))([A-Za-z0-9._*\-]{8,})",
    re.IGNORECASE,
)


class BaselineValidationError(ValueError):
    """Raised when a manual baseline update violates safety guards."""


def _row_to_reading_dict(row: sqlite3.Row) -> Dict[str, Any]:
    data = dict(row)
    if "accepted" in data:
        data["accepted"] = bool(data["accepted"])
    return data


def redact_sensitive_text(text: str, extra_secrets: Iterable[str] = ()) -> str:
    """Redacts API key literals and provider-echoed partial key tokens from logs & DB fields."""
    if not text:
        return text
    cleaned = str(text)
    for secret in extra_secrets:
        if secret and len(secret) >= 6:
            cleaned = cleaned.replace(secret, "[REDACTED]")
    cleaned = _INCORRECT_API_KEY_RE.sub(r"\1[REDACTED]", cleaned)
    cleaned = _SK_KEY_RE.sub("[REDACTED_KEY]", cleaned)
    cleaned = _AUTH_HEADER_KEY_RE.sub(r"\1[REDACTED]", cleaned)
    return cleaned


def _parse_utc(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def decompose_reading_m3(reading_m3: float) -> Tuple[int, int, int, int]:
    """
    Safely decomposes a meter reading (m³) into (digital_m3, pointer_01, pointer_001, pointer_0001)
    using integer thousandths (1-liter precision) so values like 1334.138 -> (1334, 1, 3, 8)
    and 1330.9996 -> (1331, 0, 0, 0) never round into an invalid pointer digit of 10.
    """
    total_thousandths = max(0, int(round(float(reading_m3) * 1000)))
    digital_m3 = total_thousandths // 1000
    pointer_01 = (total_thousandths // 100) % 10
    pointer_001 = (total_thousandths // 10) % 10
    pointer_0001 = total_thousandths % 10
    return digital_m3, pointer_01, pointer_001, pointer_0001


DEFAULT_CALIBRATION: Dict[str, Any] = {
    # 1:1 circular-dial image pre-processing parameters
    "rotate_deg": 270,
    "center_crop_margin": 0.04,
    "target_max_dim": 1024,
    "baseline_m3": None,
    "daily_threshold_m3": 4.5,
    "continuous_leak_lph": 3.0,
    # Max plausible sustained flow rate (m³/h) used to quarantine OCR digit hallucinations
    "max_flow_m3h": 3.0,
    "active_led_indices": [1, 2, 3, 12, 13, 14],
    "led_brightness": 0.22,
    "led_color_rgb": [255, 200, 160],
    "exposure_ev": -0.4,
    "wake_interval_minutes": 180,
}


class Database:
    def __init__(
        self,
        db_path: Path,
        initial_calibration: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.db_path = db_path
        self._initial_calibration = dict(DEFAULT_CALIBRATION)
        if initial_calibration:
            for k, v in initial_calibration.items():
                if v is not None and k in self._initial_calibration:
                    self._initial_calibration[k] = v
        self._init_schema()

    @contextmanager
    def _connect(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 5000")
        conn.execute("PRAGMA synchronous = NORMAL")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS readings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    reading_m3 REAL NOT NULL,
                    digital_m3 INTEGER NOT NULL,
                    pointer_01 INTEGER NOT NULL,
                    pointer_001 INTEGER NOT NULL DEFAULT 0,
                    pointer_0001 INTEGER NOT NULL DEFAULT 0,
                    confidence TEXT NOT NULL DEFAULT 'high',
                    source TEXT NOT NULL DEFAULT 'automatic',
                    accepted INTEGER NOT NULL DEFAULT 1,
                    rejection_reason TEXT,
                    battery_voltage REAL,
                    battery_percent REAL,
                    power_mode TEXT DEFAULT 'unknown',
                    temperature_c REAL,
                    raw_llm_response TEXT,
                    cv_verification TEXT,
                    capture_id TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            # Seamless column migrations for existing databases
            existing_cols = {
                r["name"]
                for r in conn.execute("PRAGMA table_info(readings)").fetchall()
            }
            migrations = [
                ("pointer_0001", "INTEGER NOT NULL DEFAULT 0"),
                ("accepted", "INTEGER NOT NULL DEFAULT 1"),
                ("rejection_reason", "TEXT"),
                ("power_mode", "TEXT DEFAULT 'unknown'"),
                ("temperature_c", "REAL"),
                ("cv_verification", "TEXT"),
                ("capture_id", "TEXT"),
            ]
            for col_name, col_def in migrations:
                if col_name not in existing_cols:
                    conn.execute(f"ALTER TABLE readings ADD COLUMN {col_name} {col_def}")

            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_readings_created_at
                ON readings(created_at DESC)
                """
            )
            conn.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_readings_capture_id
                ON readings(capture_id)
                WHERE capture_id IS NOT NULL
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS calibration (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    config_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            row = conn.execute("SELECT id FROM calibration WHERE id = 1").fetchone()
            if row is None:
                now_iso = datetime.now(timezone.utc).isoformat()
                conn.execute(
                    "INSERT INTO calibration (id, config_json, updated_at) VALUES (1, ?, ?)",
                    (json.dumps(self._initial_calibration), now_iso),
                )

            # Scrub any historical upstream 401 error rows that echoed partial API key tokens
            leaky_rows = conn.execute(
                """
                SELECT id, rejection_reason, raw_llm_response
                FROM readings
                WHERE rejection_reason LIKE '%API key%'
                   OR rejection_reason LIKE '%sk-%'
                   OR rejection_reason LIKE '%Bearer %'
                   OR raw_llm_response LIKE '%API key%'
                   OR raw_llm_response LIKE '%sk-%'
                   OR raw_llm_response LIKE '%Bearer %'
                """
            ).fetchall()
            for r in leaky_rows:
                old_rej = r["rejection_reason"]
                old_raw = r["raw_llm_response"]
                new_rej = redact_sensitive_text(old_rej) if old_rej else old_rej
                new_raw = redact_sensitive_text(old_raw) if old_raw else old_raw
                if new_rej != old_rej or new_raw != old_raw:
                    conn.execute(
                        "UPDATE readings SET rejection_reason = ?, raw_llm_response = ? WHERE id = ?",
                        (new_rej, new_raw, r["id"]),
                    )

    def get_calibration(self) -> Dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT config_json, updated_at FROM calibration WHERE id = 1"
            ).fetchone()
            if not row:
                return dict(DEFAULT_CALIBRATION)
            stored = json.loads(row["config_json"])
            merged = {k: stored.get(k, v) for k, v in DEFAULT_CALIBRATION.items()}
            merged["updated_at"] = row["updated_at"]
            return merged

    def update_calibration(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT config_json FROM calibration WHERE id = 1"
            ).fetchone()
            stored = json.loads(row["config_json"]) if row else {}
            current = {k: stored.get(k, v) for k, v in DEFAULT_CALIBRATION.items()}
            for key, value in updates.items():
                if value is not None and key in DEFAULT_CALIBRATION:
                    current[key] = value
            conn.execute(
                "UPDATE calibration SET config_json = ?, updated_at = ? WHERE id = 1",
                (json.dumps(current), now_iso),
            )
        current["updated_at"] = now_iso
        return current

    def update_calibration_and_baseline(
        self,
        updates: Dict[str, Any],
        baseline_m3: Optional[float] = None,
        force_baseline: bool = False,
    ) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
        """
        Atomically updates calibration and (when `baseline_m3` is provided) validates
        safety guards against the latest accepted reading and inserts the `manual` row
        inside a single `BEGIN IMMEDIATE` SQLite transaction.
        """
        now_iso = datetime.now(timezone.utc).isoformat()
        inserted_reading: Optional[Dict[str, Any]] = None
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if baseline_m3 is not None:
                val = round(float(baseline_m3), 3)
                if val <= 0.0 and not force_baseline:
                    raise BaselineValidationError(
                        "Refusing 0.0 m³ baseline (would risk resetting Home Assistant total_increasing); "
                        "set force_baseline=true to confirm."
                    )
                prev_row = conn.execute(
                    "SELECT reading_m3 FROM readings WHERE accepted = 1 ORDER BY created_at DESC, id DESC LIMIT 1"
                ).fetchone()
                if prev_row is not None and val < float(prev_row["reading_m3"]) and not force_baseline:
                    raise BaselineValidationError(
                        f"Refusing to lower baseline ({val:.3f} m³ < current {float(prev_row['reading_m3']):.3f} m³); "
                        "set force_baseline=true to confirm."
                    )

            row = conn.execute(
                "SELECT config_json FROM calibration WHERE id = 1"
            ).fetchone()
            stored = json.loads(row["config_json"]) if row else {}
            current = {k: stored.get(k, v) for k, v in DEFAULT_CALIBRATION.items()}
            for key, value in updates.items():
                if value is not None and key in DEFAULT_CALIBRATION:
                    current[key] = value
            if baseline_m3 is not None:
                current["baseline_m3"] = round(float(baseline_m3), 3)
            conn.execute(
                "UPDATE calibration SET config_json = ?, updated_at = ? WHERE id = 1",
                (json.dumps(current), now_iso),
            )

            if baseline_m3 is not None:
                val = round(float(baseline_m3), 3)
                dig, p01, p001, p0001 = decompose_reading_m3(val)
                cursor = conn.execute(
                    """
                    INSERT INTO readings (
                        reading_m3, digital_m3, pointer_01, pointer_001, pointer_0001,
                        confidence, source, accepted, rejection_reason,
                        battery_voltage, battery_percent, power_mode, temperature_c,
                        raw_llm_response, cv_verification, capture_id, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        val,
                        dig,
                        p01,
                        p001,
                        p0001,
                        "manual",
                        "manual",
                        1,
                        None,
                        None,
                        None,
                        "unknown",
                        None,
                        None,
                        None,
                        None,
                        now_iso,
                    ),
                )
                inserted_reading = {
                    "id": cursor.lastrowid,
                    "reading_m3": val,
                    "digital_m3": dig,
                    "pointer_01": p01,
                    "pointer_001": p001,
                    "pointer_0001": p0001,
                    "confidence": "manual",
                    "source": "manual",
                    "accepted": True,
                    "rejection_reason": None,
                    "battery_voltage": None,
                    "battery_percent": None,
                    "power_mode": "unknown",
                    "temperature_c": None,
                    "cv_verification": None,
                    "capture_id": None,
                    "created_at": now_iso,
                }
        current["updated_at"] = now_iso
        return current, inserted_reading

    def insert_reading(
        self,
        reading_m3: float,
        digital_m3: int,
        pointer_01: int,
        pointer_001: int = 0,
        confidence: str = "high",
        source: str = "automatic",
        accepted: bool = True,
        rejection_reason: Optional[str] = None,
        battery_voltage: Optional[float] = None,
        battery_percent: Optional[float] = None,
        power_mode: str = "unknown",
        temperature_c: Optional[float] = None,
        raw_llm_response: Optional[str] = None,
        created_at: Optional[datetime] = None,
        pointer_0001: int = 0,
        cv_verification: Optional[str] = None,
        capture_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        dt = created_at or datetime.now(timezone.utc)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        else:
            dt = dt.astimezone(timezone.utc)
        ts = dt.isoformat()
        accepted_int = 1 if accepted else 0
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO readings (
                    reading_m3, digital_m3, pointer_01, pointer_001, pointer_0001,
                    confidence, source, accepted, rejection_reason,
                    battery_voltage, battery_percent, power_mode, temperature_c,
                    raw_llm_response, cv_verification, capture_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    round(reading_m3, 3),
                    digital_m3,
                    pointer_01,
                    pointer_001,
                    pointer_0001,
                    confidence,
                    source,
                    accepted_int,
                    rejection_reason,
                    battery_voltage,
                    battery_percent,
                    power_mode,
                    temperature_c,
                    raw_llm_response,
                    cv_verification,
                    capture_id,
                    ts,
                ),
            )
            reading_id = cursor.lastrowid
        return {
            "id": reading_id,
            "reading_m3": round(reading_m3, 3),
            "digital_m3": digital_m3,
            "pointer_01": pointer_01,
            "pointer_001": pointer_001,
            "pointer_0001": pointer_0001,
            "confidence": confidence,
            "source": source,
            "accepted": accepted,
            "rejection_reason": rejection_reason,
            "battery_voltage": battery_voltage,
            "battery_percent": battery_percent,
            "power_mode": power_mode,
            "temperature_c": temperature_c,
            "cv_verification": cv_verification,
            "capture_id": capture_id,
            "created_at": ts,
        }

    def get_reading_by_capture_id(self, capture_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM readings WHERE capture_id = ? LIMIT 1",
                (capture_id,),
            ).fetchone()
            return _row_to_reading_dict(row) if row else None

    def get_latest_reading(self) -> Optional[Dict[str, Any]]:
        """Returns the latest ACCEPTED meter reading (protects HA & LLM baseline from outliers)."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM readings WHERE accepted = 1 ORDER BY created_at DESC, id DESC LIMIT 1"
            ).fetchone()
            return dict(row) if row else None

    def get_latest_hardware_event(self) -> Optional[Dict[str, Any]]:
        """
        Returns the most recent AUTOMATIC Pi wakeup record (even if OCR was quarantined)
        for battery, power mode, pipe temperature, and staleness status.
        Manual baseline updates are excluded so they can never mask a dead/offline Pi.
        """
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM readings WHERE source = 'automatic' ORDER BY created_at DESC, id DESC LIMIT 1"
            ).fetchone()
            return dict(row) if row else None

    def get_last_known_battery_percent(self) -> Optional[float]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT battery_percent FROM readings
                WHERE source = 'automatic' AND battery_percent IS NOT NULL
                ORDER BY created_at DESC, id DESC LIMIT 1
                """
            ).fetchone()
            return float(row["battery_percent"]) if row else None

    def get_previous_reading(
        self, before_id: int, before_created_at: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            return self._get_previous_reading_conn(conn, before_id, before_created_at)

    @staticmethod
    def _get_previous_reading_conn(
        conn: sqlite3.Connection,
        before_id: int,
        before_created_at: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        if before_created_at is None:
            cur = conn.execute(
                "SELECT created_at FROM readings WHERE id = ? LIMIT 1",
                (before_id,),
            ).fetchone()
            before_created_at = cur["created_at"] if cur else None
        if before_created_at is not None:
            row = conn.execute(
                """
                SELECT * FROM readings
                WHERE accepted = 1
                  AND (created_at < ? OR (created_at = ? AND id < ?))
                ORDER BY created_at DESC, id DESC
                LIMIT 1
                """,
                (before_created_at, before_created_at, before_id),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM readings WHERE accepted = 1 AND id < ? ORDER BY created_at DESC, id DESC LIMIT 1",
                (before_id,),
            ).fetchone()
        return dict(row) if row else None

    def get_reading_near_timestamp(self, target_dt: datetime) -> Optional[Dict[str, Any]]:
        if target_dt.tzinfo is None:
            target_dt = target_dt.replace(tzinfo=timezone.utc)
        else:
            target_dt = target_dt.astimezone(timezone.utc)
        target_iso = target_dt.isoformat()
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM readings
                WHERE accepted = 1 AND created_at <= ?
                ORDER BY created_at DESC, id DESC
                LIMIT 1
                """,
                (target_iso,),
            ).fetchone()
            if row:
                return dict(row)
            oldest = conn.execute(
                "SELECT * FROM readings WHERE accepted = 1 ORDER BY created_at ASC, id ASC LIMIT 1"
            ).fetchone()
            return dict(oldest) if oldest else None

    def get_recent_readings(
        self,
        limit: int = 48,
        include_rejected: bool = True,
        source: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        conditions: List[str] = []
        params: List[Any] = []
        if not include_rejected:
            conditions.append("accepted = 1")
        if source is not None:
            conditions.append("source = ?")
            params.append(source)
        clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM readings {clause} ORDER BY created_at DESC, id DESC LIMIT ?",
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    def count_quarantined_readings(self) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM readings WHERE accepted = 0"
            ).fetchone()
            return int(row["cnt"]) if row else 0

    def compute_telemetry_summary(self) -> Dict[str, Any]:
        """Compute full Home Assistant telemetry status payload on a single SQLite connection."""
        with self._connect() as conn:
            latest_row = conn.execute(
                "SELECT * FROM readings WHERE accepted = 1 ORDER BY created_at DESC, id DESC LIMIT 1"
            ).fetchone()
            latest = dict(latest_row) if latest_row else None

            hw_row = conn.execute(
                "SELECT * FROM readings WHERE source = 'automatic' ORDER BY created_at DESC, id DESC LIMIT 1"
            ).fetchone()
            hw_event = dict(hw_row) if hw_row else None

            cal_row = conn.execute(
                "SELECT config_json, updated_at FROM calibration WHERE id = 1"
            ).fetchone()
            if cal_row:
                stored_cal = json.loads(cal_row["config_json"])
                calib = {k: stored_cal.get(k, v) for k, v in DEFAULT_CALIBRATION.items()}
            else:
                calib = dict(DEFAULT_CALIBRATION)

            batt_pct_row = None
            if not (hw_event and hw_event["battery_percent"] is not None):
                batt_pct_row = conn.execute(
                    """
                    SELECT battery_percent FROM readings
                    WHERE source = 'automatic' AND battery_percent IS NOT NULL
                    ORDER BY created_at DESC, id DESC LIMIT 1
                    """
                ).fetchone()

            wake_min = int(calib.get("wake_interval_minutes", 180))

            # Hardware telemetry (battery, power_mode, garage pipe temperature, staleness)
            batt_v = hw_event["battery_voltage"] if hw_event else None
            batt_pct = (
                hw_event["battery_percent"]
                if (hw_event and hw_event["battery_percent"] is not None)
                else (float(batt_pct_row["battery_percent"]) if batt_pct_row else None)
            )
            pwr_mode = hw_event["power_mode"] if hw_event else "unknown"
            temp_c = hw_event["temperature_c"] if hw_event else None
            freeze_warning = bool(temp_c is not None and float(temp_c) <= 2.5)
            last_ocr_status = (
                "ok"
                if (hw_event is None or hw_event.get("accepted", 1) == 1)
                else f"quarantined: {hw_event.get('rejection_reason')}"
            )

            now_utc = datetime.now(timezone.utc)
            sensor_stale = True
            if hw_event is not None:
                hw_dt = _parse_utc(hw_event["created_at"])
                age_min = (now_utc - hw_dt).total_seconds() / 60.0
                sensor_stale = age_min > max(120.0, wake_min * 2.5)

            if latest is None:
                baseline = calib.get("baseline_m3")
                b_dig, b_p01, b_p001, b_p0001 = (
                    decompose_reading_m3(float(baseline))
                    if baseline is not None
                    else (None, None, None, None)
                )
                # CRITICAL FOR HOME ASSISTANT `total_increasing`:
                # Return None (null) when uninitialized instead of 0.0 so HA does NOT record
                # a fake +1330 m³ consumption spike when the first real reading arrives!
                return {
                    "reading_m3": round(float(baseline), 3) if baseline is not None else None,
                    "reading_liters": int(round(float(baseline) * 1000)) if baseline is not None else None,
                    "digital_m3": b_dig,
                    "pointer_01": b_p01,
                    "pointer_001": b_p001,
                    "pointer_0001": b_p0001,
                    "delta_last_m3": 0.0,
                    "delta_last_liters": 0.0,
                    "delta_24h_m3": 0.0,
                    "delta_24h_liters": 0.0,
                    "flow_rate_lph": 0.0,
                    "leak_detected": False,
                    "alert_threshold_exceeded": False,
                    "freeze_warning": freeze_warning,
                    "sensor_stale": sensor_stale,
                    "battery_voltage": batt_v,
                    "battery_percent": batt_pct,
                    "power_mode": pwr_mode,
                    "temperature_c": temp_c,
                    "confidence": "manual" if baseline is not None else "uninitialized",
                    "last_ocr_status": last_ocr_status,
                    "source": "baseline" if baseline is not None else "none",
                    "last_updated": None,
                    "last_seen": hw_event["created_at"] if hw_event else None,
                }

            latest_val = float(latest["reading_m3"])
            latest_dt = _parse_utc(latest["created_at"])

            # Fetch recent accepted automatic readings once for both manual-safe flow rate and leak check
            recent_auto_rows = conn.execute(
                """
                SELECT * FROM readings
                WHERE accepted = 1 AND source = 'automatic'
                ORDER BY created_at DESC, id DESC
                LIMIT 16
                """
            ).fetchall()
            recent_auto = [dict(r) for r in recent_auto_rows]

            # Exclude manual baseline adjustments from causing bogus flow_rate_lph spikes:
            # - If latest reading is automatic, compare against its immediate chronological predecessor
            #   (supports initial automatic reading after a manual baseline).
            # - If latest reading is manual, use the latest two accepted automatic readings instead.
            delta_last_m3 = 0.0
            flow_rate_lph = 0.0
            flow_new: Optional[Dict[str, Any]] = None
            flow_old: Optional[Dict[str, Any]] = None
            if latest.get("source") == "automatic":
                flow_new = latest
                flow_old = self._get_previous_reading_conn(
                    conn, int(latest["id"]), latest.get("created_at")
                )
            elif len(recent_auto) >= 2:
                flow_new = recent_auto[0]
                flow_old = recent_auto[1]

            if flow_new is not None and flow_old is not None:
                delta_last_m3 = max(
                    0.0, round(float(flow_new["reading_m3"]) - float(flow_old["reading_m3"]), 3)
                )
                new_dt = _parse_utc(flow_new["created_at"])
                old_dt = _parse_utc(flow_old["created_at"])
                elapsed_hours = max((new_dt - old_dt).total_seconds() / 3600.0, 1e-3)
                if elapsed_hours >= 0.05:
                    flow_rate_lph = round((delta_last_m3 * 1000.0) / elapsed_hours, 2)

            dt_24h_ago = latest_dt - timedelta(hours=24)
            target_iso = dt_24h_ago.isoformat()
            ref_row = conn.execute(
                """
                SELECT * FROM readings
                WHERE accepted = 1 AND created_at <= ?
                ORDER BY created_at DESC, id DESC
                LIMIT 1
                """,
                (target_iso,),
            ).fetchone()
            if ref_row is None:
                ref_row = conn.execute(
                    "SELECT * FROM readings WHERE accepted = 1 ORDER BY created_at ASC, id ASC LIMIT 1"
                ).fetchone()
            ref_24h = dict(ref_row) if ref_row else None

            delta_24h_m3 = 0.0
            if ref_24h is not None:
                raw_delta_24h = max(0.0, latest_val - float(ref_24h["reading_m3"]))
                ref_dt = _parse_utc(ref_24h["created_at"])
                span_hours = (latest_dt - ref_dt).total_seconds() / 3600.0
                # If the Pi was offline for >28h, normalize to a 24h equivalent so multi-day
                # outages do not inflate delta_24h_m3 and trigger false daily usage alerts.
                if span_hours > 28.0:
                    delta_24h_m3 = round(raw_delta_24h * (24.0 / span_hours), 3)
                else:
                    delta_24h_m3 = round(raw_delta_24h, 3)

            # Continuous leak detection on automatic readings only (excludes manual baseline edits).
            # With coarse wake intervals (>= 2.75h, i.e. 3h+ allowing slight RTC/boot jitter),
            # require 6 consecutive intervals (18h at 3h default, 24h at 4h, spanning overnight
            # sleep hours) so normal daytime usage never false-triggers.
            # With finer intervals (< 2.75h), require at least 6h of continuous flow (min 3
            # intervals, e.g. 3×2h or 6×1h) so short daytime bursts on a 1h schedule do not false-trigger.
            leak_threshold_lph = float(calib.get("continuous_leak_lph", 3.0))
            leak_detected = False
            if len(recent_auto) >= 4:
                intervals = []
                for i in range(len(recent_auto) - 1):
                    r_new = recent_auto[i]
                    r_old = recent_auto[i + 1]
                    dt_h = (
                        _parse_utc(r_new["created_at"]) - _parse_utc(r_old["created_at"])
                    ).total_seconds() / 3600.0
                    if dt_h < 0.1:
                        continue
                    d_liters = (float(r_new["reading_m3"]) - float(r_old["reading_m3"])) * 1000.0
                    intervals.append((dt_h, d_liters, d_liters / dt_h))

                if len(intervals) >= 3:
                    avg_dt_h = sum(dt_h for dt_h, _, _ in intervals[:3]) / 3.0
                    if avg_dt_h >= 2.75:
                        required_intervals = 6
                    elif avg_dt_h < 1.5:
                        required_intervals = max(3, min(12, math.ceil(6.0 / max(0.1, avg_dt_h))))
                    else:
                        required_intervals = 3
                    if len(intervals) >= required_intervals:
                        window = intervals[:required_intervals]
                        total_h = sum(dt_h for dt_h, _, _ in window)
                        total_liters = sum(d_l for _, d_l, _ in window)
                        window_avg_lph = total_liters / total_h if total_h > 0 else 0.0
                        leak_detected = (
                            window_avg_lph >= leak_threshold_lph
                            and all(
                                d_l > 0.0 and rate >= max(0.1, leak_threshold_lph - (10.0 / dt_h))
                                for dt_h, d_l, rate in window
                            )
                        )

            daily_threshold_m3 = float(calib.get("daily_threshold_m3", 4.5))
            alert_exceeded = delta_24h_m3 >= daily_threshold_m3

            return {
                "reading_m3": round(latest_val, 3),
                "reading_liters": int(round(latest_val * 1000)),
                "digital_m3": int(latest["digital_m3"]),
                "pointer_01": int(latest["pointer_01"]),
                "pointer_001": int(latest["pointer_001"]),
                "pointer_0001": int(latest.get("pointer_0001") or 0),
                "delta_last_m3": delta_last_m3,
                "delta_last_liters": round(delta_last_m3 * 1000.0, 1),
                "delta_24h_m3": delta_24h_m3,
                "delta_24h_liters": round(delta_24h_m3 * 1000.0, 1),
                "flow_rate_lph": flow_rate_lph,
                "leak_detected": leak_detected,
                "alert_threshold_exceeded": alert_exceeded,
                "freeze_warning": freeze_warning,
                "sensor_stale": sensor_stale,
                "battery_voltage": batt_v,
                "battery_percent": batt_pct,
                "power_mode": pwr_mode,
                "temperature_c": temp_c,
                "confidence": latest["confidence"],
                "last_ocr_status": last_ocr_status,
                "source": latest["source"],
                "last_updated": latest["created_at"],
                "last_seen": hw_event["created_at"] if hw_event else latest["created_at"],
            }
