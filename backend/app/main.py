import asyncio
from collections import OrderedDict
import hmac
import json
import logging
import os
import re
import tempfile
import time
import urllib.parse
from datetime import datetime, timezone
import math
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response
from pydantic import BaseModel, Field, field_validator

from .config import Settings, load_dotenv
from .database import BaselineValidationError, Database, decompose_reading_m3, redact_sensitive_text
from .image_processing import preprocess_meter_image
from .pointer_cv import detect_sensus820_pointers
from .setup_ui import SETUP_HTML
from .vision_ocr import (
    PlausibilityResult,
    VisionOCRClient,
    confirm_large_jump,
    fuse_ocr_with_cv,
    is_large_jump,
    validate_reading_plausibility,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("aquatrack.backend")

APP_VERSION = "2.3.0"
SAFE_QUARANTINE_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+\.jpg$")
SAFE_CAPTURE_ID_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
ALLOWED_POWER_MODES = {"unknown", "battery", "usb_5v"}
UPLOAD_CHUNK_BYTES = 64 * 1024
MAX_REJECTION_REASON_CHARS = 200
MAX_RAW_ERROR_CHARS = 500
RECENT_CAPTURE_CACHE_MAX = 32
MIN_RETRY_BUDGET_SECONDS = 10.0


def _sanitize_capture_id(raw: Optional[str]) -> str:
    cleaned = (raw or "").strip()
    if not cleaned:
        return ""
    if not SAFE_CAPTURE_ID_RE.match(cleaned):
        raise HTTPException(
            status_code=400,
            detail="Invalid X-Capture-Id header (allowed: 1-128 chars of [A-Za-z0-9._:-])",
        )
    return cleaned


def _validate_finite_range(
    value: Optional[float], name: str, lo: float, hi: float
) -> Optional[float]:
    if value is None:
        return None
    if not math.isfinite(value) or value < lo or value > hi:
        raise HTTPException(
            status_code=422,
            detail=f"{name} must be a finite number in [{lo}, {hi}]",
        )
    return value


def _truncate_text(text: str, max_chars: int) -> str:
    cleaned = " ".join(str(text).split())
    if len(cleaned) <= max_chars:
        return cleaned
    return cleaned[: max_chars - 3] + "..."


def _write_bytes_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent),
        prefix=f".{path.name}.",
        suffix=".tmp",
    )
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


async def _read_upload_limited(upload: UploadFile, max_bytes: int) -> bytes:
    """Reads an UploadFile in chunks, aborting with HTTP 413 before buffering oversized payloads."""
    buf = bytearray()
    while True:
        chunk = await upload.read(UPLOAD_CHUNK_BYTES)
        if not chunk:
            break
        buf.extend(chunk)
        if len(buf) > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Image exceeds max upload size ({max_bytes} bytes)",
            )
    return bytes(buf)


def _archive_quarantined_images(
    quarantined_dir: Path,
    raw_bytes: bytes,
    processed_bytes: bytes,
    keep_pairs: int = 20,
) -> Dict[str, str]:
    """
    Saves raw + processed copies of a quarantined or failed OCR capture so glare/focus
    issues can still be diagnosed after subsequent wake cycles overwrite `latest_*.jpg`.
    """
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    raw_name = f"q_{ts}_raw.jpg"
    proc_name = f"q_{ts}_processed.jpg"
    _write_bytes_atomic(quarantined_dir / raw_name, raw_bytes)
    _write_bytes_atomic(quarantined_dir / proc_name, processed_bytes)

    max_files = max(2, int(keep_pairs) * 2)
    existing = sorted(
        (p for p in quarantined_dir.iterdir() if p.is_file() and p.suffix == ".jpg"),
        key=lambda p: p.name,
        reverse=True,
    )
    for stale in existing[max_files:]:
        try:
            stale.unlink()
        except OSError:
            pass

    return {"raw": raw_name, "processed": proc_name}


class CalibrationUpdateRequest(BaseModel):
    baseline_m3: Optional[float] = Field(default=None, ge=0.0)
    force_baseline: bool = Field(default=False)
    rotate_deg: Optional[int] = Field(default=None, ge=-360, le=360)
    center_crop_margin: Optional[float] = Field(default=None, ge=0.0, le=0.35)
    target_max_dim: Optional[int] = Field(default=None, ge=256, le=2048)
    daily_threshold_m3: Optional[float] = Field(default=None, gt=0.0)
    max_flow_m3h: Optional[float] = Field(default=None, gt=0.1, le=20.0)
    active_led_indices: Optional[List[int]] = None
    led_brightness: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    led_color_rgb: Optional[List[int]] = None
    exposure_ev: Optional[float] = Field(default=None, ge=-2.5, le=2.0)
    wake_interval_minutes: Optional[int] = Field(default=None, ge=5, le=1440)

    @field_validator("active_led_indices")
    @classmethod
    def _validate_led_indices(cls, value: Optional[List[int]]) -> Optional[List[int]]:
        if value is None:
            return None
        if not value:
            raise ValueError("active_led_indices must contain at least one LED index (0-15)")
        invalid = [i for i in value if i < 0 or i >= 16]
        if invalid:
            raise ValueError(f"active_led_indices out of range 0..15: {invalid}")
        return list(dict.fromkeys(value))

    @field_validator("led_color_rgb")
    @classmethod
    def _validate_led_color(cls, value: Optional[List[int]]) -> Optional[List[int]]:
        if value is None:
            return None
        if len(value) != 3 or any(c < 0 or c > 255 for c in value):
            raise ValueError("led_color_rgb must be a 3-element list of integers in 0..255")
        return value


def _extract_edge_config(calib: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "active_led_indices": calib["active_led_indices"],
        "led_brightness": calib["led_brightness"],
        "led_color_rgb": calib["led_color_rgb"],
        "exposure_ev": calib.get("exposure_ev", -0.4),
        "wake_interval_minutes": calib["wake_interval_minutes"],
    }


def create_app(
    settings: Optional[Settings] = None,
    ocr_client: Optional[VisionOCRClient] = None,
) -> FastAPI:
    if settings is None:
        load_dotenv()
    cfg = settings or Settings()
    logging.getLogger().setLevel(getattr(logging, cfg.log_level, logging.INFO))
    db = Database(cfg.db_path, initial_calibration=cfg.default_calibration_overrides())
    vision = ocr_client or VisionOCRClient(cfg)

    app = FastAPI(
        title="AquaTrack Home Assistant Backend",
        version=APP_VERSION,
        description="Water meter OCR, plausibility validation, and Witty Pi 4 L3V7 telemetry backend for Home Assistant.",
    )
    app.state.settings = cfg
    app.state.db = db
    app.state.vision = vision
    app.state.recent_captures: OrderedDict[str, Dict[str, Any]] = OrderedDict()
    app.state.inflight_captures: Dict[str, Dict[str, Any]] = {}

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.url.path == "/setup":
            response.headers.setdefault(
                "Content-Security-Policy",
                "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                "script-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'",
            )
        return response

    latest_raw_path = cfg.images_dir / "latest_raw.jpg"
    latest_processed_path = cfg.images_dir / "latest_processed.jpg"

    def require_api_key(
        x_api_key: Optional[str] = Header(default=None),
        authorization: Optional[str] = Header(default=None),
    ) -> None:
        """Enforces optional AQUATRACK_API_KEY on mutating endpoints when configured."""
        if not cfg.api_key:
            return
        provided = (x_api_key or "").strip()
        if not provided and authorization and authorization.lower().startswith("bearer "):
            provided = authorization[7:].strip()
        if not provided or not hmac.compare_digest(provided, cfg.api_key):
            raise HTTPException(
                status_code=401,
                detail="Invalid or missing API key (provide X-API-Key or Authorization: Bearer)",
            )

    @app.get("/health")
    def health() -> Dict[str, Any]:
        host = urllib.parse.urlparse(cfg.llm_base_url).hostname or ""
        return {
            "status": "ok",
            "service": "aquatrack-backend",
            "version": APP_VERSION,
            "llm_model": cfg.llm_model,
            "llm_endpoint_host": host,
            "has_api_key": bool(cfg.llm_api_key),
            "auth_enabled": bool(cfg.api_key),
            "quarantined_count": db.count_quarantined_readings(),
        }

    @app.get("/setup", response_class=HTMLResponse)
    def setup_page() -> str:
        return SETUP_HTML

    @app.get("/api/ha/status")
    def get_home_assistant_status() -> Dict[str, Any]:
        """
        Primary REST endpoint polled by Home Assistant's `rest` integration.
        Exposes reading_m3, delta_24h_m3, battery_percent, battery_voltage,
        power_mode, temperature_c, freeze_warning, sensor_stale,
        and alert_threshold_exceeded.
        """
        return db.compute_telemetry_summary()

    @app.get("/api/meter/history")
    def get_readings_history(limit: int = Query(default=48, ge=1, le=500)) -> Dict[str, Any]:
        items = db.get_recent_readings(limit=limit)
        return {"count": len(items), "readings": items}

    @app.get("/api/meter/calibration")
    def get_calibration() -> Dict[str, Any]:
        return db.get_calibration()

    @app.post("/api/meter/calibration", dependencies=[Depends(require_api_key)])
    def update_calibration(req: CalibrationUpdateRequest) -> Dict[str, Any]:
        updates: Dict[str, Any] = {}
        if req.rotate_deg is not None:
            updates["rotate_deg"] = int(req.rotate_deg) % 360
        if req.center_crop_margin is not None:
            updates["center_crop_margin"] = req.center_crop_margin
        if req.target_max_dim is not None:
            updates["target_max_dim"] = req.target_max_dim
        if req.daily_threshold_m3 is not None:
            updates["daily_threshold_m3"] = req.daily_threshold_m3
        if req.max_flow_m3h is not None:
            updates["max_flow_m3h"] = req.max_flow_m3h
        if req.active_led_indices is not None:
            updates["active_led_indices"] = req.active_led_indices
        if req.led_brightness is not None:
            updates["led_brightness"] = req.led_brightness
        if req.led_color_rgb is not None:
            updates["led_color_rgb"] = req.led_color_rgb
        if req.exposure_ev is not None:
            updates["exposure_ev"] = req.exposure_ev
        if req.wake_interval_minutes is not None:
            updates["wake_interval_minutes"] = req.wake_interval_minutes

        try:
            updated_calib, _ = db.update_calibration_and_baseline(
                updates,
                baseline_m3=req.baseline_m3,
                force_baseline=req.force_baseline,
            )
        except BaselineValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        if latest_raw_path.exists():
            try:
                processed_jpeg = preprocess_meter_image(
                    latest_raw_path.read_bytes(), updated_calib
                )
                _write_bytes_atomic(latest_processed_path, processed_jpeg)
            except Exception as exc:
                logger.warning("Could not refresh pre-processed image preview: %s", exc)

        return {
            "status": "updated",
            "calibration": updated_calib,
            "telemetry": db.compute_telemetry_summary(),
        }

    @app.post("/api/meter/ingest", dependencies=[Depends(require_api_key)])
    async def ingest_meter_capture(
        image: UploadFile = File(...),
        battery_voltage: Optional[float] = Form(default=None),
        battery_percent: Optional[float] = Form(default=None),
        power_mode: str = Form(default="unknown"),
        temperature_c: Optional[float] = Form(default=None),
        skip_ocr: bool = Form(default=False),
        x_capture_id: Optional[str] = Header(default=None),
    ) -> Dict[str, Any]:
        """
        Receives a captured meter photo + Witty Pi 4 L3V7 I2C telemetry pushed by the
        Pi Zero 2 W on RTC wake. Pre-processes the single photo, runs Vision OCR with
        plausibility verification + 1-shot retry on suspicious jumps, and quarantines
        any remaining outliers so Home Assistant's `total_increasing` Water Dashboard
        can never be corrupted while still updating battery & garage pipe temperature.
        """
        capture_id = _sanitize_capture_id(x_capture_id) if not skip_ocr else ""
        battery_voltage = _validate_finite_range(battery_voltage, "battery_voltage", 0.0, 20.0)
        battery_percent = _validate_finite_range(battery_percent, "battery_percent", 0.0, 100.0)
        temperature_c = _validate_finite_range(temperature_c, "temperature_c", -50.0, 100.0)
        power_mode = (power_mode or "unknown").strip().lower()
        if power_mode not in ALLOWED_POWER_MODES:
            raise HTTPException(
                status_code=422,
                detail=f"power_mode must be one of {sorted(ALLOWED_POWER_MODES)}",
            )

        def _cache_capture_response(cid: str, payload: Dict[str, Any]) -> None:
            app.state.recent_captures[cid] = payload
            app.state.recent_captures.move_to_end(cid)
            while len(app.state.recent_captures) > RECENT_CAPTURE_CACHE_MAX:
                app.state.recent_captures.popitem(last=False)

        def _lookup_existing_capture(cid: str) -> Optional[Dict[str, Any]]:
            cached = app.state.recent_captures.get(cid)
            if cached is not None:
                return cached
            stored = db.get_reading_by_capture_id(cid)
            if stored is None:
                return None
            if stored["accepted"]:
                status_str = "ok"
            elif stored.get("confidence") == "failed":
                status_str = "ocr_failed_telemetry_saved"
            else:
                status_str = "quarantined"
            payload = {
                "status": status_str,
                "reading": stored,
                "telemetry": db.compute_telemetry_summary(),
                "edge_config": _extract_edge_config(db.get_calibration()),
            }
            _cache_capture_response(cid, payload)
            return payload

        if capture_id:
            existing = _lookup_existing_capture(capture_id)
            if existing is not None:
                logger.info("Returning cached idempotent response for X-Capture-Id=%s", capture_id)
                return existing

        lock_entry: Optional[Dict[str, Any]] = None
        if capture_id:
            lock_entry = app.state.inflight_captures.get(capture_id)
            if lock_entry is None:
                lock_entry = {"lock": asyncio.Lock(), "waiters": 0}
                app.state.inflight_captures[capture_id] = lock_entry
            lock_entry["waiters"] += 1
            await lock_entry["lock"].acquire()

        try:
            if capture_id:
                existing = _lookup_existing_capture(capture_id)
                if existing is not None:
                    logger.info("Returning cached idempotent response for X-Capture-Id=%s", capture_id)
                    return existing

            image_bytes = await _read_upload_limited(image, cfg.max_upload_bytes)
            if not image_bytes:
                raise HTTPException(status_code=400, detail="Empty image uploaded")

            calib = db.get_calibration()
            try:
                processed_jpeg = await asyncio.to_thread(
                    preprocess_meter_image, image_bytes, calib
                )
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

            await asyncio.to_thread(_write_bytes_atomic, latest_raw_path, image_bytes)
            await asyncio.to_thread(_write_bytes_atomic, latest_processed_path, processed_jpeg)
            edge_cfg = _extract_edge_config(calib)

            if skip_ocr:
                return {
                    "status": "stored_preview_only",
                    "edge_config": edge_cfg,
                }

            prev_reading = db.get_latest_reading()
            prev_m3 = (
                float(prev_reading["reading_m3"])
                if prev_reading is not None
                else calib.get("baseline_m3")
            )
            elapsed_hours: Optional[float] = None
            if prev_reading is not None and prev_reading.get("created_at"):
                prev_dt = datetime.fromisoformat(prev_reading["created_at"])
                if prev_dt.tzinfo is None:
                    prev_dt = prev_dt.replace(tzinfo=timezone.utc)
                elapsed_hours = max(
                    0.01, (datetime.now(timezone.utc) - prev_dt).total_seconds() / 3600.0
                )

            max_flow = float(calib.get("max_flow_m3h", 3.0))
            ocr_deadline = time.monotonic() + max(5.0, float(cfg.llm_total_budget_seconds))

            async def _call_ocr(hint: Optional[str] = None):
                if isinstance(app.state.vision, VisionOCRClient):
                    return await app.state.vision.read_meter_image(
                        processed_jpeg,
                        previous_reading_m3=prev_m3,
                        verification_hint=hint,
                        deadline_monotonic=ocr_deadline,
                    )
                return await app.state.vision.read_meter_image(
                    processed_jpeg,
                    previous_reading_m3=prev_m3,
                    verification_hint=hint,
                )

            cv_result = await asyncio.to_thread(detect_sensus820_pointers, processed_jpeg)
            cv_summary: Optional[Dict[str, Any]] = None

            try:
                ocr_result = await _call_ocr()
                ocr_result, cv_summary, cv_hint = fuse_ocr_with_cv(
                    ocr_result=ocr_result,
                    cv_result=cv_result,
                    previous_reading_m3=prev_m3,
                    elapsed_hours=elapsed_hours,
                    max_flow_m3h=max_flow,
                    is_final_pass=False,
                )
                check = validate_reading_plausibility(
                    reading_m3=ocr_result.reading_m3,
                    confidence=ocr_result.confidence,
                    previous_reading_m3=prev_m3,
                    elapsed_hours=elapsed_hours,
                    max_flow_m3h=max_flow,
                )
                pass1_m3 = ocr_result.reading_m3
                pass2_done = False
                large_jump = is_large_jump(pass1_m3, prev_m3)
                needs_retry = (
                    (
                        (not check.accepted)
                        or large_jump
                        or bool(ocr_result.gear_conflict)
                        or bool(cv_hint)
                        or (ocr_result.confidence == "low")
                    )
                    and (ocr_deadline - time.monotonic()) >= MIN_RETRY_BUDGET_SECONDS
                )
                if needs_retry:
                    reasons: List[str] = []
                    if not check.accepted and check.reason:
                        reasons.append(f"plausibility rejected ({check.reason})")
                    elif large_jump:
                        reasons.append(
                            f"unusually large jump from the previous {prev_m3:.3f} m³; "
                            f"re-read each m³ roller digit independently"
                        )
                    if ocr_result.gear_conflict:
                        reasons.append(f"10:1 mechanical gear conflict ({ocr_result.gear_conflict})")
                    if cv_hint:
                        reasons.append(cv_hint)
                    if ocr_result.confidence == "low":
                        reasons.append("initial pass reported low confidence")
                    reason_str = "; ".join(reasons)
                    hint = (
                        f"Initial pass read {ocr_result.reading_m3:.3f} m³ ({reason_str}). "
                        f"Re-inspect every roller digit and the SHARP POINTED TIP (not the rounded hub) "
                        f"of each red pointer bottom-up (x0,001 -> x0,01 -> x0,1 -> m³) to verify 10:1 "
                        f"gear alignment, and do not confuse white/green LED reflections on the glass "
                        f"with digit strokes."
                    )
                    logger.warning(
                        "OCR pass 1 flagged (%s); running verification pass...",
                        reason_str,
                    )
                    try:
                        pass2_result = await _call_ocr(hint=hint)
                        pass2_result, pass2_cv_summary, _ = fuse_ocr_with_cv(
                            ocr_result=pass2_result,
                            cv_result=cv_result,
                            previous_reading_m3=prev_m3,
                            elapsed_hours=elapsed_hours,
                            max_flow_m3h=max_flow,
                            is_final_pass=True,
                        )
                        if pass2_result.gear_conflict:
                            logger.warning(
                                "OCR pass 2 still has 10:1 gear conflict (%s); capping confidence to low",
                                pass2_result.gear_conflict,
                            )
                            pass2_result.confidence = "low"
                        pass2_check = validate_reading_plausibility(
                            reading_m3=pass2_result.reading_m3,
                            confidence=pass2_result.confidence,
                            previous_reading_m3=prev_m3,
                            elapsed_hours=elapsed_hours,
                            max_flow_m3h=max_flow,
                        )
                        ocr_result = pass2_result
                        cv_summary = pass2_cv_summary
                        check = pass2_check
                        pass2_done = True
                    except Exception as pass2_exc:
                        safe_pass2 = redact_sensitive_text(
                            str(pass2_exc), (cfg.llm_api_key, cfg.api_key)
                        )
                        logger.warning(
                            "OCR pass 2 failed (%s); preserving pass 1 result (%.3f m³, accepted=%s)",
                            _truncate_text(safe_pass2, MAX_REJECTION_REASON_CHARS),
                            ocr_result.reading_m3,
                            check.accepted,
                        )
                        if isinstance(cv_summary, dict):
                            cv_summary = dict(cv_summary)
                            cv_summary["pass2_error"] = _truncate_text(safe_pass2, 120)
                elif (
                    (not check.accepted)
                    or large_jump
                    or bool(ocr_result.gear_conflict)
                    or bool(cv_hint)
                    or (ocr_result.confidence == "low")
                ):
                    logger.warning(
                        "Skipping OCR pass 2 retry because only %.1fs remain in total budget (< %.1fs)",
                        max(0.0, ocr_deadline - time.monotonic()),
                        MIN_RETRY_BUDGET_SECONDS,
                    )
            except Exception as exc:
                safe_exc = redact_sensitive_text(str(exc), (cfg.llm_api_key, cfg.api_key))
                logger.error("Vision OCR failed (saving hardware telemetry as quarantined): %s", safe_exc)
                await asyncio.to_thread(
                    _archive_quarantined_images,
                    cfg.quarantined_dir,
                    image_bytes,
                    processed_jpeg,
                    cfg.quarantine_keep_count,
                )
                fallback_val = float(prev_m3) if prev_m3 is not None else 0.0
                fb_dig, fb_p01, fb_p001, fb_p0001 = decompose_reading_m3(fallback_val)
                saved_err = db.insert_reading(
                    reading_m3=fallback_val,
                    digital_m3=fb_dig,
                    pointer_01=fb_p01,
                    pointer_001=fb_p001,
                    pointer_0001=fb_p0001,
                    confidence="failed",
                    source="automatic",
                    accepted=False,
                    rejection_reason=_truncate_text(
                        f"llm_error: {safe_exc}", MAX_REJECTION_REASON_CHARS
                    ),
                    battery_voltage=battery_voltage,
                    battery_percent=battery_percent,
                    power_mode=power_mode,
                    temperature_c=temperature_c,
                    raw_llm_response=_truncate_text(safe_exc, MAX_RAW_ERROR_CHARS),
                    capture_id=capture_id or None,
                )
                result_payload = {
                    "status": "ocr_failed_telemetry_saved",
                    "reading": saved_err,
                    "telemetry": db.compute_telemetry_summary(),
                    "edge_config": edge_cfg,
                }
                if capture_id:
                    _cache_capture_response(capture_id, result_payload)
                return result_payload

            if check.accepted and is_large_jump(ocr_result.reading_m3, prev_m3):
                check = confirm_large_jump(
                    ocr_result.reading_m3, prev_m3, pass1_m3 if pass2_done else None
                )
                if (
                    (check.reason or "").startswith(("unverified_jump", "unconfirmed_jump"))
                    and db.is_jump_confirmed_by_earlier_photo(ocr_result.reading_m3)
                ):
                    check = PlausibilityResult(True, None)
            elif (
                (check.reason or "").startswith("backward_jump")
                and ocr_result.confidence in ("high", "medium")
                and not ocr_result.gear_conflict
            ):
                recovered_m3 = db.recover_from_misread(ocr_result.reading_m3, max_flow)
                if recovered_m3 is not None:
                    check = PlausibilityResult(True, None)
                    ocr_result.reading_m3 = recovered_m3
                    (
                        ocr_result.digital_m3,
                        ocr_result.pointer_01,
                        ocr_result.pointer_001,
                        ocr_result.pointer_0001,
                    ) = decompose_reading_m3(recovered_m3)

            if not check.accepted:
                await asyncio.to_thread(
                    _archive_quarantined_images,
                    cfg.quarantined_dir,
                    image_bytes,
                    processed_jpeg,
                    cfg.quarantine_keep_count,
                )

            saved = db.insert_reading(
                reading_m3=ocr_result.reading_m3,
                digital_m3=ocr_result.digital_m3,
                pointer_01=ocr_result.pointer_01,
                pointer_001=ocr_result.pointer_001,
                pointer_0001=ocr_result.pointer_0001,
                confidence=ocr_result.confidence,
                source="automatic",
                accepted=check.accepted,
                rejection_reason=(
                    _truncate_text(check.reason, MAX_REJECTION_REASON_CHARS)
                    if check.reason
                    else None
                ),
                battery_voltage=battery_voltage,
                battery_percent=battery_percent,
                power_mode=power_mode,
                temperature_c=temperature_c,
                raw_llm_response=ocr_result.raw_response,
                cv_verification=(
                    json.dumps(cv_summary, separators=(",", ":"))
                    if cv_summary is not None
                    else None
                ),
                capture_id=capture_id or None,
            )

            result_payload = {
                "status": "ok" if check.accepted else "quarantined",
                "reading": saved,
                "telemetry": db.compute_telemetry_summary(),
                "edge_config": edge_cfg,
            }
            if capture_id:
                _cache_capture_response(capture_id, result_payload)
            return result_payload
        finally:
            if lock_entry is not None:
                lock_entry["waiters"] -= 1
                lock_entry["lock"].release()
                if lock_entry["waiters"] == 0:
                    app.state.inflight_captures.pop(capture_id, None)

    @app.get("/api/meter/quarantined")
    def list_quarantined_images() -> Dict[str, Any]:
        files = sorted(
            (p.name for p in cfg.quarantined_dir.iterdir() if p.is_file() and p.suffix == ".jpg"),
            reverse=True,
        )
        return {"count": len(files), "files": files}

    @app.get("/api/meter/quarantined/{filename}")
    def get_quarantined_image(filename: str) -> Response:
        if not SAFE_QUARANTINE_NAME_RE.match(filename):
            raise HTTPException(status_code=400, detail="Invalid filename")
        target = (cfg.quarantined_dir / filename).resolve()
        if target.parent != cfg.quarantined_dir.resolve() or not target.is_file():
            raise HTTPException(status_code=404, detail="Quarantined image not found")
        return FileResponse(target, media_type="image/jpeg")

    @app.get("/api/meter/latest-photo")
    def get_latest_photo() -> Response:
        if not latest_raw_path.exists():
            raise HTTPException(status_code=404, detail="No raw meter photo captured yet")
        return FileResponse(
            latest_raw_path,
            media_type="image/jpeg",
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/meter/latest-processed")
    def get_latest_processed() -> Response:
        if not latest_processed_path.exists():
            raise HTTPException(
                status_code=404, detail="No pre-processed meter image generated yet"
            )
        return FileResponse(
            latest_processed_path,
            media_type="image/jpeg",
            headers={"Cache-Control": "no-store"},
        )

    return app


_default_app: Optional[FastAPI] = None


def __getattr__(name: str) -> Any:
    """Lazily creates the default ASGI app only when `app.main:app` is actually loaded."""
    global _default_app
    if name == "app":
        if _default_app is None:
            _default_app = create_app()
        return _default_app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
