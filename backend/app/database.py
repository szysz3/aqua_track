import json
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
    "daily_threshold_m3": 1.0,
    "continuous_leak_lph": 3.0,
    # Max plausible sustained flow rate (m³/h) used to quarantine OCR digit hallucinations
    "max_flow_m3h": 2.0,
    "active_led_indices": [1, 2, 3, 12, 13, 14],
    "led_brightness": 0.22,
    "led_color_rgb": [255, 200, 160],
    "exposure_ev": -0.4,
    "wake_interval_minutes": 240,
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
                    raw_llm_response, cv_verification, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
            "created_at": ts,
        }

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

    def get_previous_reading(self, before_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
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
        """Compute full Home Assistant telemetry status payload."""
        latest = self.get_latest_reading()
        hw_event = self.get_latest_hardware_event()
        calib = self.get_calibration()
        wake_min = int(calib.get("wake_interval_minutes", 240))

        # Hardware telemetry (battery, power_mode, garage pipe temperature, staleness)
        batt_v = hw_event["battery_voltage"] if hw_event else None
        batt_pct = (
            hw_event["battery_percent"]
            if (hw_event and hw_event["battery_percent"] is not None)
            else self.get_last_known_battery_percent()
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
                "last_updated": hw_event["created_at"] if hw_event else None,
                "last_seen": hw_event["created_at"] if hw_event else None,
            }

        latest_val = float(latest["reading_m3"])
        latest_dt = _parse_utc(latest["created_at"])

        prev = self.get_previous_reading(int(latest["id"]))
        delta_last_m3 = 0.0
        flow_rate_lph = 0.0
        if prev is not None:
            delta_last_m3 = max(0.0, round(latest_val - float(prev["reading_m3"]), 3))
            prev_dt = _parse_utc(prev["created_at"])
            elapsed_hours = max((latest_dt - prev_dt).total_seconds() / 3600.0, 1e-3)
            if elapsed_hours >= 0.05:
                flow_rate_lph = round((delta_last_m3 * 1000.0) / elapsed_hours, 2)

        dt_24h_ago = latest_dt - timedelta(hours=24)
        ref_24h = self.get_reading_near_timestamp(dt_24h_ago)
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
        # With coarse wake intervals (>= 3h, e.g. default 4h), require 6 consecutive intervals
        # (24h, spanning overnight sleep hours) so normal daytime usage never false-triggers.
        # With finer intervals (< 3h, e.g. 1–2h), 3 consecutive intervals suffice.
        # Fetch 16 recent rows so occasional short bench-test intervals (< 6 min) never
        # starve the 6-interval window, and allow 10 L (0.01 m³) worst-case quantization
        # (e.g. when x0,001 is occluded behind the glass peg) so a genuine 3.0–4.9 L/h
        # continuous leak on a 4h schedule is reliably detected.
        recent_auto = self.get_recent_readings(
            limit=16, include_rejected=False, source="automatic"
        )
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
                required_intervals = 6 if avg_dt_h >= 3.0 else 3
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

        daily_threshold_m3 = float(calib.get("daily_threshold_m3", 1.0))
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
