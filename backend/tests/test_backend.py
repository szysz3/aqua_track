import io
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Union
from PIL import Image
from fastapi.testclient import TestClient

from app.config import Settings, normalize_llm_base_url
from app.database import decompose_reading_m3
from app.main import create_app
from app.vision_ocr import (
    OCRReadingResult,
    VisionOCRClient,
    parse_llm_json_response,
    reconcile_meter_reading,
    validate_reading_plausibility,
)


class DummyVisionOCR:
    def __init__(self, results: Union[OCRReadingResult, List[OCRReadingResult]]) -> None:
        self.results = results if isinstance(results, list) else [results]
        self.calls = 0
        self.hints: List[str] = []

    async def read_meter_image(
        self,
        processed_jpeg: bytes,
        previous_reading_m3=None,
        verification_hint=None,
    ) -> OCRReadingResult:
        assert len(processed_jpeg) > 100
        if verification_hint:
            self.hints.append(verification_hint)
        idx = min(self.calls, len(self.results) - 1)
        self.calls += 1
        return self.results[idx]


def _make_test_jpeg() -> bytes:
    img = Image.new("RGB", (800, 600), color=(210, 210, 210))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def test_rollover_reconciliation():
    assert reconcile_meter_reading(1331, 9, 2, previous_reading_m3=1330.88) == 1330.92
    assert reconcile_meter_reading(1330, 0, 2, previous_reading_m3=1330.96) == 1331.02
    assert reconcile_meter_reading(1330, 4, 5, previous_reading_m3=1330.47) == 1330.47


def test_plausibility_validation():
    # Normal increment accepted
    assert validate_reading_plausibility(1330.65, "high", 1330.40, elapsed_hours=4.0).accepted
    # Implausible +500 m³ glare hallucination (e.g. 1330 -> 1830) rejected
    spike = validate_reading_plausibility(1830.40, "high", 1330.40, elapsed_hours=4.0)
    assert not spike.accepted
    assert "implausible_spike" in (spike.reason or "")
    # Default 3.0 m³/h allows +9.0 m³ in a 3h window while still catching +10 m³ tens-digit errors
    assert validate_reading_plausibility(1339.40, "high", 1330.40, elapsed_hours=3.0).accepted
    tens_glitch = validate_reading_plausibility(1340.40, "high", 1330.40, elapsed_hours=3.0)
    assert not tens_glitch.accepted
    assert "implausible_spike" in (tens_glitch.reason or "")
    # Impossible backward jump rejected
    back = validate_reading_plausibility(1329.10, "high", 1330.40, elapsed_hours=4.0)
    assert not back.accepted
    assert "backward_jump" in (back.reason or "")


def test_parse_llm_json_response():
    raw = '```json\n{"digital_m3": 1330, "pointer_01": 4, "pointer_001": 6, "confidence": "high"}\n```'
    res = parse_llm_json_response(raw, previous_reading_m3=1330.40)
    assert res.reading_m3 == 1330.46
    assert res.digital_m3 == 1330
    assert res.pointer_01 == 4
    assert res.pointer_001 == 6


def test_uninitialized_status_prevents_ha_zero_spike(tmp_path: Path):
    settings = Settings(data_dir=tmp_path)
    app = create_app(settings=settings)
    client = TestClient(app)

    ha = client.get("/api/ha/status").json()
    assert ha["reading_m3"] is None
    assert ha["battery_percent"] is None
    assert ha["sensor_stale"] is True
    assert "leak_detected" not in ha


def test_ingest_quarantine_and_home_assistant_status(tmp_path: Path):
    settings = Settings(data_dir=tmp_path)
    dummy_ocr = DummyVisionOCR(
        [
            # Capture 1: valid reading 1330.52
            OCRReadingResult(1330, 5, 2, 1330.52, "high", '{"digital_m3":1330}'),
            # Capture 2 (Pass 1): LED glare makes 1330 look like 1830 (+500 m³ spike!)
            OCRReadingResult(1830, 5, 2, 1830.52, "high", '{"digital_m3":1830}'),
            # Capture 2 (Pass 2 verification retry): still hallucinates 1830 -> must quarantine!
            OCRReadingResult(1830, 5, 2, 1830.52, "high", '{"digital_m3":1830}'),
            # Capture 3 (Pass 1): hallucinates 1830, Pass 2 corrects to 1330.60 on USB power!
            OCRReadingResult(1830, 6, 0, 1830.60, "medium", '{"digital_m3":1830}'),
            OCRReadingResult(1330, 6, 0, 1330.60, "high", '{"digital_m3":1330}'),
        ]
    )
    app = create_app(settings=settings, ocr_client=dummy_ocr)
    client = TestClient(app)

    # 1. Set manual baseline & pre-processing rotation
    res_cal = client.post(
        "/api/meter/calibration",
        json={"baseline_m3": 1330.40, "rotate_deg": 270, "center_crop_margin": 0.08},
    )
    assert res_cal.status_code == 200
    assert res_cal.json()["telemetry"]["reading_m3"] == 1330.40

    # 2. Ingest valid photo + Witty Pi 4 L3V7 telemetry
    jpeg_bytes = _make_test_jpeg()
    res_ing = client.post(
        "/api/meter/ingest",
        files={"image": ("meter.jpg", jpeg_bytes, "image/jpeg")},
        data={
            "battery_voltage": "4.04",
            "battery_percent": "89.5",
            "power_mode": "battery",
            "temperature_c": "8.25",
        },
    )
    assert res_ing.status_code == 200
    assert res_ing.json()["status"] == "ok"
    assert dummy_ocr.calls == 1

    ha = client.get("/api/ha/status").json()
    assert ha["reading_m3"] == 1330.52
    assert ha["delta_last_m3"] == 0.12
    assert ha["battery_voltage"] == 4.04
    assert ha["battery_percent"] == 89.5
    assert ha["temperature_c"] == 8.25
    assert ha["freeze_warning"] is False
    assert ha["sensor_stale"] is False

    # 3. Ingest +500 m³ outlier spike during cold snap (1.5°C):
    #    Triggers 1 verification retry, quarantines reading_m3 (HA stays at 1330.52),
    #    AND still updates pipe freeze warning & battery telemetry!
    res_spike = client.post(
        "/api/meter/ingest",
        files={"image": ("meter.jpg", jpeg_bytes, "image/jpeg")},
        data={
            "battery_voltage": "3.98",
            "battery_percent": "85.0",
            "power_mode": "battery",
            "temperature_c": "1.5",
        },
    )
    assert res_spike.status_code == 200
    assert res_spike.json()["status"] == "quarantined"
    assert dummy_ocr.calls == 3
    assert len(dummy_ocr.hints) == 1

    ha_after_spike = client.get("/api/ha/status").json()
    assert ha_after_spike["reading_m3"] == 1330.52
    assert ha_after_spike["battery_voltage"] == 3.98
    assert ha_after_spike["temperature_c"] == 1.5
    assert ha_after_spike["freeze_warning"] is True
    assert ha_after_spike["last_ocr_status"].startswith("quarantined:")

    # 4. Ingest while USB-C charging (power_mode=usb_5v, no battery_percent):
    #    Pass 1 fails, Pass 2 self-corrects to 1330.60, battery_percent retains 85.0%!
    res_usb = client.post(
        "/api/meter/ingest",
        files={"image": ("meter.jpg", jpeg_bytes, "image/jpeg")},
        data={
            "battery_voltage": "5.06",
            "power_mode": "usb_5v",
            "temperature_c": "6.0",
        },
    )
    assert res_usb.status_code == 200
    assert res_usb.json()["status"] == "ok"
    ha_usb = client.get("/api/ha/status").json()
    assert ha_usb["reading_m3"] == 1330.60
    assert ha_usb["power_mode"] == "usb_5v"
    assert ha_usb["battery_percent"] == 85.0
    assert ha_usb["last_ocr_status"] == "ok"


def test_azure_ai_foundry_request_building(tmp_path: Path):
    assert (
        normalize_llm_base_url(
            "https://example-resource.services.ai.azure.com/api/projects/example-project"
        )
        == "https://example-resource.services.ai.azure.com/api/projects/example-project/openai/v1/chat/completions"
    )

    azure_settings = Settings(
        data_dir=tmp_path,
        llm_api_key="test-azure-key",
        llm_base_url="https://example-resource.services.ai.azure.com/api/projects/example-project",
        llm_model="gpt-6.1-terra",
    )
    client = VisionOCRClient(azure_settings)
    url, headers, body = client._build_request(_make_test_jpeg(), previous_reading_m3=1330.40)

    assert url.endswith("/api/projects/example-project/openai/v1/chat/completions")
    assert headers["api-key"] == "test-azure-key"
    assert "Authorization" not in headers
    assert body["model"] == "gpt-6.1-terra"
    assert body["max_completion_tokens"] == 4096
    assert body["reasoning_effort"] == "medium"
    assert "max_tokens" not in body
    assert "temperature" not in body
    assert body["response_format"] == {"type": "json_object"}
    assert body["messages"][0]["content"][1]["image_url"]["detail"] == "high"

    dashscope_settings = Settings(
        data_dir=tmp_path,
        llm_api_key="test-dash-key",
        llm_base_url="https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions",
        llm_model="qwen-vl-max",
    )
    dash_client = VisionOCRClient(dashscope_settings)
    _, dash_headers, dash_body = dash_client._build_request(_make_test_jpeg())

    assert dash_headers["Authorization"] == "Bearer test-dash-key"
    assert "api-key" not in dash_headers
    assert dash_body["temperature"] == 0.0
    assert dash_body["max_tokens"] == 512
    assert "max_completion_tokens" not in dash_body


def test_production_safeguards_wal_quarantine_archive_upload_limit_and_backup(tmp_path: Path):
    import sqlite3
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    from backup_db import backup_sqlite

    settings = Settings(
        data_dir=tmp_path,
        llm_api_key="super-secret-do-not-leak",
        llm_base_url="https://example-resource.services.ai.azure.com/api/projects/example-project",
        llm_model="gpt-6.1-terra",
        default_daily_threshold_m3=1.5,
        max_upload_bytes=1024 * 1024,
        quarantine_keep_count=1,
    )
    dummy_ocr = DummyVisionOCR(
        [
            # Always hallucinate +500 m³ spike to trigger quarantine archiving
            OCRReadingResult(1830, 5, 2, 1830.52, "high", '{"digital_m3":1830}'),
        ]
    )
    app = create_app(settings=settings, ocr_client=dummy_ocr)
    client = TestClient(app)

    # 1. Verify SQLite WAL mode is enabled and Settings defaults seeded calibration
    conn = sqlite3.connect(settings.db_path)
    journal_mode = conn.execute("PRAGMA journal_mode").fetchone()[0].lower()
    conn.close()
    assert journal_mode == "wal"

    calib = client.get("/api/meter/calibration").json()
    assert calib["daily_threshold_m3"] == 1.5
    assert "continuous_leak_lph" not in calib

    # 2. Verify /health exposes safe metadata and never leaks the API key
    health = client.get("/health").json()
    assert health["status"] == "ok"
    assert health["llm_endpoint_host"] == "example-resource.services.ai.azure.com"
    assert health["has_api_key"] is True
    assert "super-secret-do-not-leak" not in str(health)

    # 3. Verify oversized upload is rejected with HTTP 413
    oversized = b"\xff\xd8" + b"\x00" * (settings.max_upload_bytes + 10)
    res_big = client.post(
        "/api/meter/ingest",
        files={"image": ("huge.jpg", oversized, "image/jpeg")},
    )
    assert res_big.status_code == 413

    # 4. Trigger two quarantined ingests and verify archive + retention cap (keep=1 pair = 2 files)
    client.post("/api/meter/calibration", json={"baseline_m3": 1330.40})
    jpeg_bytes = _make_test_jpeg()
    for _ in range(2):
        res_q = client.post(
            "/api/meter/ingest",
            files={"image": ("meter.jpg", jpeg_bytes, "image/jpeg")},
        )
        assert res_q.status_code == 200
        assert res_q.json()["status"] == "quarantined"

    q_list = client.get("/api/meter/quarantined").json()
    assert q_list["count"] == 2
    first_file = q_list["files"][0]
    assert client.get(f"/api/meter/quarantined/{first_file}").status_code == 200
    assert client.get("/api/meter/quarantined/..%2F..%2Fetc%2Fpasswd").status_code in (400, 404)

    # 5. Verify online SQLite backup creates a valid readable DB copy
    backup_file = backup_sqlite(settings.db_path, tmp_path / "backups", keep=5)
    assert backup_file.is_file()
    b_conn = sqlite3.connect(backup_file)
    count = b_conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0]
    b_conn.close()
    assert count >= 3


def test_rollover_preserves_legitimate_high_usage():
    # Genuine +1.20 m³ garden watering landing on .80 must NOT be decremented by 1 m³
    assert reconcile_meter_reading(1331, 8, 0, previous_reading_m3=1330.60) == 1331.80
    assert reconcile_meter_reading(1331, 7, 5, previous_reading_m3=1330.74) == 1331.75
    # Genuine early mechanical roller increment (prev=1330.88, p01=9) still reconciles cleanly
    assert reconcile_meter_reading(1331, 9, 2, previous_reading_m3=1330.88) == 1330.92


def test_parse_llm_json_with_commentary_braces():
    raw = (
        "Roller reads {01330} with slight glare.\n"
        '{"digital_m3": 1330, "pointer_01": 4, "pointer_001": 6, "confidence": "high"}'
    )
    res = parse_llm_json_response(raw, previous_reading_m3=1330.40)
    assert res.reading_m3 == 1330.46
    assert (res.digital_m3, res.pointer_01, res.pointer_001) == (1330, 4, 6)


def test_baseline_decomposition_guards_and_stale_isolation(tmp_path: Path):
    assert decompose_reading_m3(1330.46) == (1330, 4, 6, 0)
    assert decompose_reading_m3(1334.138) == (1334, 1, 3, 8)
    assert decompose_reading_m3(1330.996) == (1330, 9, 9, 6)
    assert decompose_reading_m3(1330.9996) == (1331, 0, 0, 0)

    app = create_app(settings=Settings(data_dir=tmp_path))
    db = app.state.db
    client = TestClient(app)

    # Uninitialized baseline pointer decomposition (1334.138 -> p01=1, p001=3, p0001=8)
    db.update_calibration({"baseline_m3": 1334.138})
    uninit = client.get("/api/ha/status").json()
    assert (
        uninit["digital_m3"],
        uninit["pointer_01"],
        uninit["pointer_001"],
        uninit["pointer_0001"],
    ) == (1334, 1, 3, 8)

    # Accidental 0.0 m³ tap from Home Assistant must be rejected without force_baseline
    res_zero = client.post("/api/meter/calibration", json={"baseline_m3": 0.0})
    assert res_zero.status_code == 400

    # Set valid reading 5 days ago -> sensor must be stale
    old_dt = datetime.now(timezone.utc) - timedelta(days=5)
    db.insert_reading(
        1334.40,
        1334,
        4,
        0,
        source="automatic",
        battery_voltage=3.9,
        battery_percent=80.0,
        power_mode="battery",
        temperature_c=9.0,
        created_at=old_dt,
    )
    assert client.get("/api/ha/status").json()["sensor_stale"] is True

    # Lowering baseline below 1334.40 is blocked unless force_baseline=true
    res_lower = client.post("/api/meter/calibration", json={"baseline_m3": 1334.10})
    assert res_lower.status_code == 400

    # Raising baseline to 1334.9996 must decompose cleanly (p01=0, never 10) AND keep sensor_stale=True!
    res_up = client.post("/api/meter/calibration", json={"baseline_m3": 1334.9996})
    assert res_up.status_code == 200
    tel = res_up.json()["telemetry"]
    assert (
        tel["digital_m3"],
        tel["pointer_01"],
        tel["pointer_001"],
        tel["pointer_0001"],
    ) == (1335, 0, 0, 0)
    assert tel["sensor_stale"] is True
    assert tel["last_seen"] == old_dt.isoformat()


def test_delta_24h_prorated_after_multi_day_outage(tmp_path: Path):
    app = create_app(settings=Settings(data_dir=tmp_path, default_daily_threshold_m3=1.0))
    db = app.state.db
    t0 = datetime(2026, 11, 25, 0, 0, tzinfo=timezone.utc)
    db.insert_reading(1330.00, 1330, 0, 0, created_at=t0)
    # 72h outage with +1.50 m³ total usage -> 0.50 m³/24h (must NOT exceed 1.0 m³ daily threshold)
    db.insert_reading(1331.50, 1331, 5, 0, created_at=t0 + timedelta(hours=72))
    summary = db.compute_telemetry_summary()
    assert summary["delta_24h_m3"] == 0.5
    assert summary["alert_threshold_exceeded"] is False


def test_strict_calibration_validation_api_key_auth_and_cache_headers(tmp_path: Path):
    settings = Settings(data_dir=tmp_path, api_key="test-secret-token")
    dummy_ocr = DummyVisionOCR(OCRReadingResult(1330, 5, 0, 1330.50, "high", '{"digital_m3":1330}'))
    app = create_app(settings=settings, ocr_client=dummy_ocr)
    client = TestClient(app)

    health = client.get("/health").json()
    assert health["auth_enabled"] is True
    assert "test-secret-token" not in str(health)

    # Unauthorized write requests rejected
    assert client.post("/api/meter/calibration", json={"rotate_deg": 270}).status_code == 401
    assert client.post(
        "/api/meter/ingest",
        files={"image": ("meter.jpg", _make_test_jpeg(), "image/jpeg")},
        data={"skip_ocr": "true"},
    ).status_code == 401

    auth = {"X-API-Key": "test-secret-token"}
    # Arbitrary fine rotation (e.g. 145° or -35° -> 325°) is allowed; out-of-range rejected with 422
    res_rot = client.post("/api/meter/calibration", json={"rotate_deg": 145}, headers=auth)
    assert res_rot.status_code == 200
    assert res_rot.json()["calibration"]["rotate_deg"] == 145
    res_neg = client.post("/api/meter/calibration", json={"rotate_deg": -35}, headers=auth)
    assert res_neg.status_code == 200
    assert res_neg.json()["calibration"]["rotate_deg"] == 325

    # Invalid calibration params rejected with HTTP 422
    assert client.post("/api/meter/calibration", json={"rotate_deg": 999}, headers=auth).status_code == 422
    assert client.post("/api/meter/calibration", json={"active_led_indices": []}, headers=auth).status_code == 422
    assert client.post("/api/meter/calibration", json={"active_led_indices": [99]}, headers=auth).status_code == 422
    assert client.post("/api/meter/calibration", json={"led_color_rgb": [255, 200]}, headers=auth).status_code == 422

    # Authorized preview upload succeeds and serves non-cacheable images
    res_ing = client.post(
        "/api/meter/ingest",
        files={"image": ("meter.jpg", _make_test_jpeg(), "image/jpeg")},
        data={"skip_ocr": "true"},
        headers={"Authorization": "Bearer test-secret-token"},
    )
    assert res_ing.status_code == 200
    assert client.get("/api/meter/latest-photo").headers.get("cache-control") == "no-store"
    assert client.get("/api/meter/latest-processed").headers.get("cache-control") == "no-store"

    # /setup page includes live focus auto-refresh and HTML escaping
    setup_html = client.get("/setup").text
    assert "auto_refresh" in setup_html
    assert "escapeHtml" in setup_html
    assert "document.hidden" in setup_html


def test_rollover_case2_prevents_glare_spike_and_low_confidence_guard():
    # Glare misreading pointer_01=0 when prev=1330.75 must NOT fabricate +1.00 m³ (1331.00)
    reconciled = reconcile_meter_reading(1330, 0, 0, previous_reading_m3=1330.75)
    assert reconciled == 1330.00
    assert not validate_reading_plausibility(reconciled, "high", 1330.75, elapsed_hours=4.0).accepted

    # Legitimate lagging roller rollover near .96 -> .02 still reconciles cleanly
    assert reconcile_meter_reading(1330, 0, 2, previous_reading_m3=1330.96) == 1331.02

    # Low-confidence reading with > 50 L jump is rejected to force verification/quarantine
    low_jump = validate_reading_plausibility(1330.50, "low", 1330.40, elapsed_hours=4.0)
    assert not low_jump.accepted
    assert "low_confidence" in (low_jump.reason or "")
    # Tiny <= 50 L low-confidence increment remains allowed
    assert validate_reading_plausibility(1330.42, "low", 1330.40, elapsed_hours=4.0).accepted


def test_ingest_idempotency_error_truncation_and_fallback_decomposition(tmp_path: Path):
    settings = Settings(data_dir=tmp_path)
    dummy_ocr = DummyVisionOCR(OCRReadingResult(1330, 5, 2, 1330.52, "high", '{"digital_m3":1330}'))
    app = create_app(settings=settings, ocr_client=dummy_ocr)
    client = TestClient(app)

    client.post("/api/meter/calibration", json={"baseline_m3": 1330.46})
    jpeg = _make_test_jpeg()

    # Duplicate retry with same X-Capture-Id must not re-run OCR or insert duplicate rows
    r1 = client.post(
        "/api/meter/ingest",
        files={"image": ("meter.jpg", jpeg, "image/jpeg")},
        headers={"X-Capture-Id": "wake-id-123"},
    )
    r2 = client.post(
        "/api/meter/ingest",
        files={"image": ("meter.jpg", jpeg, "image/jpeg")},
        headers={"X-Capture-Id": "wake-id-123"},
    )
    assert r1.status_code == 200 and r2.status_code == 200
    assert dummy_ocr.calls == 1
    assert r1.json()["reading"]["id"] == r2.json()["reading"]["id"]

    # Oversized upstream OCR exception must be truncated & fallback components properly decomposed
    class _FailingOCR:
        async def read_meter_image(self, *args, **kwargs):
            raise RuntimeError("<html>" + ("X" * 1500) + "</html>")

    app.state.vision = _FailingOCR()
    r_err = client.post(
        "/api/meter/ingest",
        files={"image": ("meter.jpg", jpeg, "image/jpeg")},
        headers={"X-Capture-Id": "wake-id-err"},
    )
    assert r_err.status_code == 200
    err_reading = r_err.json()["reading"]
    assert len(err_reading["rejection_reason"]) <= 200
    assert (err_reading["digital_m3"], err_reading["pointer_01"], err_reading["pointer_001"]) == (1330, 5, 2)


def test_load_dotenv_inline_comments_and_atomic_backup_collision(tmp_path: Path, monkeypatch):
    import sys
    from app.config import load_dotenv

    env_file = tmp_path / ".env"
    env_file.write_text(
        'export TEST_AT_PORT=8081 # inline comment\n'
        'TEST_AT_QUOTED="abc # not a comment"\n',
        encoding="utf-8",
    )
    monkeypatch.delenv("TEST_AT_PORT", raising=False)
    monkeypatch.delenv("TEST_AT_QUOTED", raising=False)
    load_dotenv(env_file)
    assert __import__("os").environ["TEST_AT_PORT"] == "8081"
    assert __import__("os").environ["TEST_AT_QUOTED"] == "abc # not a comment"

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    from backup_db import backup_sqlite

    settings = Settings(data_dir=tmp_path / "dbtest")
    create_app(settings=settings)
    b1 = backup_sqlite(settings.db_path, tmp_path / "backups", keep=5)
    b2 = backup_sqlite(settings.db_path, tmp_path / "backups", keep=5)
    assert b1.is_file() and b2.is_file() and b1 != b2
    assert not list((tmp_path / "backups").glob("*.tmp"))


def test_liter_dial_x0001_parsing_reconciliation_and_storage(tmp_path: Path):
    # Parse full 4-component reading (1334.138 m³)
    raw = '{"digital_m3": 1334, "pointer_01": 1, "pointer_001": 3, "pointer_0001": 8, "confidence": "high"}'
    res = parse_llm_json_response(raw, previous_reading_m3=1334.120)
    assert res.reading_m3 == 1334.138
    assert (res.digital_m3, res.pointer_01, res.pointer_001, res.pointer_0001) == (1334, 1, 3, 8)

    # Graceful null fallback when x0,001 is occluded by glass peg
    raw_null = '{"digital_m3": 1334, "pointer_01": 1, "pointer_001": 4, "pointer_0001": null, "confidence": "high"}'
    res_null = parse_llm_json_response(raw_null, previous_reading_m3=1334.138)
    assert res_null.reading_m3 == 1334.140
    assert res_null.pointer_0001 == 0

    # Rollover preserves thousandths digit
    assert reconcile_meter_reading(1335, 9, 2, previous_reading_m3=1334.880, pointer_0001=7) == 1334.927
    assert reconcile_meter_reading(1334, 0, 2, previous_reading_m3=1334.960, pointer_0001=5) == 1335.025

    # End-to-end ingest persists pointer_0001 and exposes it on /api/ha/status
    app = create_app(
        settings=Settings(data_dir=tmp_path),
        ocr_client=DummyVisionOCR(
            OCRReadingResult(1334, 1, 3, 1334.138, "high", raw, pointer_0001=8)
        ),
    )
    client = TestClient(app)
    r = client.post(
        "/api/meter/ingest",
        files={"image": ("meter.jpg", _make_test_jpeg(), "image/jpeg")},
    )
    assert r.status_code == 200
    assert r.json()["reading"]["reading_m3"] == 1334.138
    assert r.json()["reading"]["pointer_0001"] == 8
    ha = client.get("/api/ha/status").json()
    assert ha["reading_m3"] == 1334.138
    assert ha["reading_liters"] == 1334138
    assert ha["pointer_0001"] == 8


def test_preprocess_neutral_white_balance_and_arbitrary_rotation():
    from PIL import ImageStat
    from app.image_processing import preprocess_meter_image

    # Simulate a magenta-cast dial photo (like IMX477 under WS2812B LEDs: R=205, G=93, B=228)
    magenta_img = Image.new("RGB", (800, 600), color=(205, 93, 228))
    buf = io.BytesIO()
    magenta_img.save(buf, format="JPEG", quality=95)

    processed_bytes = preprocess_meter_image(
        buf.getvalue(),
        {"rotate_deg": 145, "center_crop_margin": 0.02, "target_max_dim": 800},
    )
    out = Image.open(io.BytesIO(processed_bytes)).convert("RGB")
    # Circular-dial framing always produces a unified 1:1 square bounded by target_max_dim
    assert out.size[0] == out.size[1]
    assert max(out.size) <= 800

    # Center region (away from rotated dark corners) must now be nearly neutral gray/white
    cx, cy = out.size[0] // 2, out.size[1] // 2
    center_crop = out.crop((cx - 80, cy - 80, cx + 80, cy + 80))
    r_mean, g_mean, b_mean = ImageStat.Stat(center_crop).mean
    assert abs(r_mean - g_mean) < 15.0
    assert abs(b_mean - g_mean) < 15.0


def test_vernier_subdial_phase_reconciliation_and_conflict_retry(tmp_path: Path):
    # 1. Exact real-world meter state (1334.137 m³: 1.4 / 3.7 / 7.4) -> clean lock, no conflict
    raw_ok = (
        '{"visual_notes": "01334 clear; LED dots away from digits", '
        '"dial_0001_pos": 7.4, "pointer_0001": 7, '
        '"dial_001_pos": 3.7, "pointer_001": 3, '
        '"dial_01_pos": 1.4, "pointer_01": 1, '
        '"digital_m3": 1334, "confidence": "high"}'
    )
    res_ok = parse_llm_json_response(raw_ok, previous_reading_m3=1334.130)
    assert res_ok.reading_m3 == 1334.137
    assert res_ok.gear_conflict is None
    assert res_ok.visual_notes and "01334" in res_ok.visual_notes

    # 2. Pre-tick boundary rounding error (dial_001 visually 3.95, x0.001=9.2, LLM wrote pointer_001=4)
    #    Vernier phase math snaps pointer_001 deterministically from 4 -> 3!
    raw_pre_tick = (
        '{"dial_0001_pos": 9.2, "pointer_0001": 9, '
        '"dial_001_pos": 3.95, "pointer_001": 4, '
        '"dial_01_pos": 1.4, "pointer_01": 1, '
        '"digital_m3": 1334, "confidence": "high"}'
    )
    res_pre = parse_llm_json_response(raw_pre_tick, previous_reading_m3=1334.130)
    assert res_pre.reading_m3 == 1334.139
    assert (res_pre.pointer_01, res_pre.pointer_001, res_pre.pointer_0001) == (1, 3, 9)
    assert res_pre.gear_conflict is None

    # 3. Post-tick under-read (dial_001 visually 3.98, x0.001=0.1, LLM wrote pointer_001=3) -> snaps 3 -> 4!
    raw_post_tick = (
        '{"dial_0001_pos": 0.1, "pointer_0001": 0, '
        '"dial_001_pos": 3.98, "pointer_001": 3, '
        '"dial_01_pos": 1.4, "pointer_01": 1, '
        '"digital_m3": 1334, "confidence": "high"}'
    )
    res_post = parse_llm_json_response(raw_post_tick, previous_reading_m3=1334.135)
    assert res_post.reading_m3 == 1334.140
    assert res_post.gear_conflict is None

    # 4. Cascading multi-dial rollover (1334.199 erroneously rounded to 2, 0, 9 -> unwrapped to 1, 9, 9)
    raw_cascade = (
        '{"dial_0001_pos": 9.3, "pointer_0001": 9, '
        '"dial_001_pos": 9.95, "pointer_001": 0, '
        '"dial_01_pos": 1.98, "pointer_01": 2, '
        '"digital_m3": 1334, "confidence": "high"}'
    )
    res_cas = parse_llm_json_response(raw_cascade, previous_reading_m3=1334.190)
    assert res_cas.reading_m3 == 1334.199
    assert res_cas.gear_conflict is None

    # 5. 180° teardrop hub-vs-tip misread on x0,01 (dial_01=1.4 vs dial_001=8.7 -> phase err ~0.47 ticks)
    #    Flags gear_conflict and triggers Pass-2 verification retry during /api/meter/ingest!
    raw_conflict = (
        '{"dial_0001_pos": 7.4, "pointer_0001": 7, '
        '"dial_001_pos": 8.7, "pointer_001": 8, '
        '"dial_01_pos": 1.4, "pointer_01": 1, '
        '"digital_m3": 1334, "confidence": "high"}'
    )
    res_bad = parse_llm_json_response(raw_conflict, previous_reading_m3=1334.130)
    assert res_bad.gear_conflict is not None and "x0,1" in res_bad.gear_conflict

    dummy_ocr = DummyVisionOCR([res_bad, res_ok])
    app = create_app(settings=Settings(data_dir=tmp_path), ocr_client=dummy_ocr)
    client = TestClient(app)
    client.post("/api/meter/calibration", json={"baseline_m3": 1334.130})

    resp = client.post(
        "/api/meter/ingest",
        files={"image": ("meter.jpg", _make_test_jpeg(), "image/jpeg")},
    )
    assert resp.status_code == 200
    assert dummy_ocr.calls == 2
    assert len(dummy_ocr.hints) == 1 and "gear conflict" in dummy_ocr.hints[0].lower()
    assert resp.json()["status"] == "ok"
    assert resp.json()["reading"]["reading_m3"] == 1334.137
    assert resp.json()["reading"]["confidence"] == "high"


def test_unified_square_dial_crop_and_inner_dial_white_balance():
    from PIL import ImageDraw, ImageStat
    from app.image_processing import preprocess_meter_image

    # Build a 4:3 image mimicking the Sensus 820 issue: bright green outer housing,
    # purple-tinted inner circular dial face, and a vivid red pointer in the inner dial.
    raw = Image.new("RGB", (1200, 900), color=(180, 232, 170))
    draw = ImageDraw.Draw(raw)
    draw.ellipse((225, 75, 975, 825), fill=(155, 108, 178))
    draw.ellipse((575, 425, 625, 475), fill=(220, 35, 35))
    buf = io.BytesIO()
    raw.save(buf, format="JPEG", quality=95)

    out_bytes = preprocess_meter_image(
        buf.getvalue(),
        {"rotate_deg": 33, "center_crop_margin": 0.08, "target_max_dim": 800},
    )
    out = Image.open(io.BytesIO(out_bytes)).convert("RGB")
    assert out.size[0] == out.size[1]
    assert out.size[0] <= 800

    # Sample the white dial face (off-center away from the red pointer dot) -> must be neutral!
    w, h = out.size
    dial_patch = out.crop((int(w * 0.28), int(h * 0.28), int(w * 0.40), int(h * 0.40)))
    r_m, g_m, b_m = ImageStat.Stat(dial_patch).mean
    assert abs(r_m - g_m) < 18.0
    assert abs(b_m - g_m) < 18.0

    # Center red pointer must stay vividly red (not washed out by background cast dampening)
    red_patch = out.crop((w // 2 - 8, h // 2 - 8, w // 2 + 8, h // 2 + 8))
    rr, rg, rb = ImageStat.Stat(red_patch).mean
    assert rr - max(rg, rb) > 80.0


def test_api_key_redaction_runtime_and_startup_migration(tmp_path: Path):
    import sqlite3
    from app.database import Database

    # 1. Seed a DB with simulated historical 401 rows echoing partial API keys
    db_path = tmp_path / "aquatrack.db"
    db = Database(db_path)
    db.insert_reading(
        reading_m3=0.0,
        digital_m3=0,
        pointer_01=0,
        pointer_001=0,
        confidence="failed",
        accepted=False,
        rejection_reason=(
            'llm_error: Vision LLM error (401): { "error": { "message": '
            '"Incorrect API key provided: sk-fake001***********************9999. You can find'
        ),
        raw_llm_response=(
            'Vision LLM error (401): { "error": { "message": '
            '"Incorrect API key provided: FakeKeyA************************************Z999. You can find'
        ),
    )

    # Re-initializing Database on startup must automatically scrub both historical columns
    Database(db_path)
    conn = sqlite3.connect(db_path)
    rej, raw_resp = conn.execute(
        "SELECT rejection_reason, raw_llm_response FROM readings LIMIT 1"
    ).fetchone()
    conn.close()
    assert "sk-fake001" not in rej and "[REDACTED]" in rej
    assert "FakeKeyA" not in raw_resp and "[REDACTED]" in raw_resp

    # 2. Runtime 401 failure during /api/meter/ingest must also redact secrets
    settings = Settings(
        data_dir=tmp_path / "rt",
        llm_api_key="super-secret-azure-token-9999",
    )

    class _AuthFailingOCR:
        async def read_meter_image(self, *args, **kwargs):
            raise RuntimeError(
                'Vision LLM error (401): {"error":{"message":"Incorrect API key provided: '
                'super-secret-azure-token-9999 and sk-live1234567890"}}'
            )

    app = create_app(settings=settings, ocr_client=_AuthFailingOCR())
    client = TestClient(app)
    res = client.post(
        "/api/meter/ingest",
        files={"image": ("meter.jpg", _make_test_jpeg(), "image/jpeg")},
    )
    assert res.status_code == 200
    hist = client.get("/api/meter/history").json()["readings"][0]
    assert "super-secret-azure-token-9999" not in (hist["rejection_reason"] or "")
    assert "sk-live1234567890" not in (hist["raw_llm_response"] or "")
    assert "[REDACTED]" in (hist["rejection_reason"] or "")


def test_reasoning_effort_400_fallback(tmp_path: Path, monkeypatch):
    import asyncio
    import json
    import urllib.error
    import app.vision_ocr as vision_ocr_mod

    seen_bodies = []

    class _OkResp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def read(self):
            payload = {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "visual_notes": "ok",
                                    "dial_0001_pos": 7.4,
                                    "pointer_0001": 7,
                                    "dial_001_pos": 3.7,
                                    "pointer_001": 3,
                                    "dial_01_pos": 1.4,
                                    "pointer_01": 1,
                                    "digital_m3": 1334,
                                    "confidence": "high",
                                }
                            )
                        }
                    }
                ]
            }
            return json.dumps(payload).encode("utf-8")

    def fake_urlopen(req, timeout=None):
        body = json.loads(req.data.decode("utf-8"))
        seen_bodies.append(body)
        if len(seen_bodies) == 1:
            raise urllib.error.HTTPError(
                req.full_url,
                400,
                "Bad Request",
                {},
                io.BytesIO(b'{"error":{"message":"Unsupported parameter: reasoning_effort"}}'),
            )
        return _OkResp()

    monkeypatch.setattr(vision_ocr_mod.urllib.request, "urlopen", fake_urlopen)
    settings = Settings(
        data_dir=tmp_path,
        llm_api_key="test-key",
        llm_base_url="https://example-resource.services.ai.azure.com/api/projects/example-project",
        llm_model="gpt-6.1-terra",
        llm_reasoning_effort="medium",
    )
    client = VisionOCRClient(settings)
    result = asyncio.run(client.read_meter_image(_make_test_jpeg(), previous_reading_m3=1334.130))
    assert len(seen_bodies) == 2
    assert seen_bodies[0].get("reasoning_effort") == "medium"
    assert "reasoning_effort" not in seen_bodies[1]
    assert result.reading_m3 == 1334.137
    assert result.confidence == "high"


def _make_synthetic_sensus820_jpeg(
    pos_01: float,
    pos_001: float,
    pos_0001: float,
    *,
    size: int = 800,
    tilt_deg: float = 0.0,
    shift_xy: tuple = (0.0, 0.0),
    occlude_0001: bool = False,
) -> bytes:
    import math
    from PIL import ImageDraw

    img = Image.new("RGB", (size, size), color=(215, 215, 215))
    draw = ImageDraw.Draw(img)

    # Large red modulator bowtie on bottom-left (must be ignored by CV triangle matcher)
    draw.ellipse(
        (int(size * 0.14), int(size * 0.66), int(size * 0.32), int(size * 0.84)),
        fill=(220, 30, 40),
    )

    # Rigid Sensus 820 triangle centers (rotated by tilt_deg around dial center and shifted)
    cx_dial, cy_dial = size * 0.50, size * 0.50
    base_centers = [
        (0.765, 0.512, True),   # x0,1 (hollow center cap on dark grey disc)
        (0.703, 0.731, False),  # x0,01
        (0.484, 0.817, False),  # x0,001
    ]
    rad_tilt = math.radians(tilt_deg)
    cos_t, sin_t = math.cos(rad_tilt), math.sin(rad_tilt)

    def _transform(nx: float, ny: float) -> tuple:
        dx = nx * size - cx_dial
        dy = ny * size - cy_dial
        rx = dx * cos_t - dy * sin_t + cx_dial + shift_xy[0] * size
        ry = dx * sin_t + dy * cos_t + cy_dial + shift_xy[1] * size
        return rx, ry

    def _draw_teardrop(cx: float, cy: float, pos: float, hollow: bool, occluded: bool) -> None:
        hub_r = size * 0.022
        disc_r = size * 0.055
        disc_col = (85, 85, 98) if hollow else (182, 178, 168)
        draw.ellipse((cx - disc_r, cy - disc_r, cx + disc_r, cy + disc_r), fill=disc_col)
        draw.ellipse((cx - hub_r, cy - hub_r, cx + hub_r, cy + hub_r), fill=(215, 28, 30))
        if not occluded:
            ang = math.radians((pos * 36.0 + tilt_deg) % 360.0)
            ux, uy = math.sin(ang), -math.cos(ang)
            px_v, py_v = -uy, ux
            tip_len = hub_r * 1.95
            base_w = hub_r * 0.65
            tip = (cx + ux * tip_len, cy + uy * tip_len)
            left_b = (cx + px_v * base_w, cy + py_v * base_w)
            right_b = (cx - px_v * base_w, cy - py_v * base_w)
            draw.polygon([left_b, right_b, tip], fill=(215, 28, 30))
        if hollow:
            cap_r = hub_r * 0.45
            draw.ellipse((cx - cap_r, cy - cap_r, cx + cap_r, cy + cap_r), fill=(80, 82, 94))

    positions = [pos_01, pos_001, pos_0001]
    for idx, ((nx, ny, hollow), pos) in enumerate(zip(base_centers, positions)):
        rx, ry = _transform(nx, ny)
        _draw_teardrop(rx, ry, pos, hollow=hollow, occluded=(occlude_0001 and idx == 2))

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def test_pointer_cv_synthetic_all_angles_tilt_and_occlusion():
    from app.pointer_cv import detect_sensus820_pointers

    # Plain non-meter grey image must cleanly return None
    assert detect_sensus820_pointers(_make_test_jpeg()) is None

    # Test 5 diverse meter states including rollovers, +6° camera tilt, and framing shift
    cases = [
        (1.374, 3.74, 7.4, 0.0, (0.0, 0.0), (1, 3, 7)),
        (1.448, 4.48, 4.8, 0.0, (0.0, 0.0), (1, 4, 4)),
        (0.994, 9.94, 9.4, 6.0, (-0.03, 0.02), (0, 9, 9)),
        (9.023, 0.23, 2.3, -5.0, (0.02, -0.02), (9, 0, 2)),
        (6.581, 5.81, 8.1, 3.5, (0.0, 0.0), (6, 5, 8)),
    ]
    for p01, p001, p0001, tilt, shift, expected in cases:
        jpeg = _make_synthetic_sensus820_jpeg(
            p01, p001, p0001, tilt_deg=tilt, shift_xy=shift
        )
        cv = detect_sensus820_pointers(jpeg)
        assert cv is not None, f"Failed to detect pointers for {expected}"
        assert cv.gear_locked is True
        assert (cv.pointer_01, cv.pointer_001, cv.pointer_0001) == expected

    # Occluded x0,001 (symmetric blob behind glass peg) -> must NOT fabricate pointer_0001
    occ_jpeg = _make_synthetic_sensus820_jpeg(1.42, 4.25, 2.5, occlude_0001=True)
    cv_occ = detect_sensus820_pointers(occ_jpeg)
    assert cv_occ is not None
    assert cv_occ.dial_0001.valid is False
    assert cv_occ.gear_locked is False
    assert cv_occ.two_dial_locked is True
    assert cv_occ.pointer_0001 is None
    assert (cv_occ.pointer_01, cv_occ.pointer_001) == (1, 4)


def test_hybrid_cv_llm_fusion_refines_p0001_and_retries_major_conflict(tmp_path: Path):
    import json

    # Case 1: Photo shows 1334.144; LLM reads 1334.140 with wrong p0001=0 -> CV refines p0001 in Pass 1
    meter_jpeg = _make_synthetic_sensus820_jpeg(1.448, 4.48, 4.80)
    llm_wrong_p0001 = OCRReadingResult(
        digital_m3=1334,
        pointer_01=1,
        pointer_001=4,
        reading_m3=1334.140,
        confidence="high",
        raw_response='{"digital_m3":1334,"pointer_01":1,"pointer_001":4,"pointer_0001":0,"confidence":"high"}',
        pointer_0001=0,
    )
    dummy1 = DummyVisionOCR([llm_wrong_p0001])
    app1 = create_app(settings=Settings(data_dir=tmp_path / "case1"), ocr_client=dummy1)
    client1 = TestClient(app1)
    client1.post(
        "/api/meter/calibration",
        json={"baseline_m3": 1334.137, "rotate_deg": 0, "center_crop_margin": 0.0},
    )

    r1 = client1.post(
        "/api/meter/ingest",
        files={"image": ("meter.jpg", meter_jpeg, "image/jpeg")},
    )
    assert r1.status_code == 200
    assert dummy1.calls == 1  # Refined in Pass 1 with zero extra LLM calls!
    reading1 = r1.json()["reading"]
    assert reading1["reading_m3"] == 1334.144
    assert reading1["pointer_0001"] == 4
    cv_meta1 = json.loads(reading1["cv_verification"])
    assert cv_meta1["status"] == "cv_refined_p0001"
    assert cv_meta1["gear_locked"] is True

    # Case 2: Major dial disagreement (LLM misreads x0,01 as 9 -> 1334.190 vs CV 1334.144)
    # Must trigger Pass-2 verification retry with optical geometry hint and confirm 1334.144!
    llm_wrong_major = OCRReadingResult(
        digital_m3=1334,
        pointer_01=1,
        pointer_001=9,
        reading_m3=1334.190,
        confidence="high",
        raw_response='{"digital_m3":1334,"pointer_01":1,"pointer_001":9,"pointer_0001":0,"confidence":"high"}',
        pointer_0001=0,
    )
    llm_fixed_pass2 = OCRReadingResult(
        digital_m3=1334,
        pointer_01=1,
        pointer_001=4,
        reading_m3=1334.144,
        confidence="high",
        raw_response='{"digital_m3":1334,"pointer_01":1,"pointer_001":4,"pointer_0001":4,"confidence":"high"}',
        pointer_0001=4,
    )
    dummy2 = DummyVisionOCR([llm_wrong_major, llm_fixed_pass2])
    app2 = create_app(settings=Settings(data_dir=tmp_path / "case2"), ocr_client=dummy2)
    client2 = TestClient(app2)
    client2.post(
        "/api/meter/calibration",
        json={"baseline_m3": 1334.137, "rotate_deg": 0, "center_crop_margin": 0.0},
    )

    r2 = client2.post(
        "/api/meter/ingest",
        files={"image": ("meter.jpg", meter_jpeg, "image/jpeg")},
    )
    assert r2.status_code == 200
    assert dummy2.calls == 2
    assert len(dummy2.hints) == 1 and "optical red-tip geometry" in dummy2.hints[0].lower()
    reading2 = r2.json()["reading"]
    assert reading2["reading_m3"] == 1334.144
    cv_meta2 = json.loads(reading2["cv_verification"])
    assert cv_meta2["status"] == "llm_cv_agreed_pass2"

    # Case 3: Unreadable LLM output must NEVER be overridden by CV
    llm_unreadable = OCRReadingResult(
        digital_m3=1334,
        pointer_01=1,
        pointer_001=4,
        reading_m3=1334.140,
        confidence="unreadable",
        raw_response='{"digital_m3":1334,"pointer_01":1,"pointer_001":4,"confidence":"unreadable"}',
        pointer_0001=0,
    )
    dummy3 = DummyVisionOCR([llm_unreadable, llm_unreadable])
    app3 = create_app(settings=Settings(data_dir=tmp_path / "case3"), ocr_client=dummy3)
    client3 = TestClient(app3)
    client3.post(
        "/api/meter/calibration",
        json={"baseline_m3": 1334.137, "rotate_deg": 0, "center_crop_margin": 0.0},
    )
    r3 = client3.post(
        "/api/meter/ingest",
        files={"image": ("meter.jpg", meter_jpeg, "image/jpeg")},
    )
    assert r3.status_code == 200
    assert r3.json()["status"] == "quarantined"
    cv_meta3 = json.loads(r3.json()["reading"]["cv_verification"])
    assert cv_meta3["status"] == "skipped_llm_unreadable"


def test_parse_llm_json_strict_types_and_unreadable_null():
    import pytest

    res_unreadable = parse_llm_json_response(
        '{"digital_m3": null, "pointer_01": null, "pointer_001": null, "confidence": "unreadable"}',
        previous_reading_m3=1334.125,
    )
    assert res_unreadable.confidence == "unreadable"
    assert res_unreadable.reading_m3 == 1334.125

    for bad_raw in (
        '{"digital_m3": true, "pointer_01": 0, "pointer_001": 0, "confidence": "high"}',
        '{"digital_m3": 1334, "pointer_01": false, "pointer_001": 0, "confidence": "high"}',
        '{"digital_m3": 1334.9, "pointer_01": 2, "pointer_001": 3, "confidence": "high"}',
        '{"digital_m3": 1334, "pointer_01": 2.9, "pointer_001": 3, "confidence": "high"}',
    ):
        with pytest.raises(ValueError):
            parse_llm_json_response(bad_raw)


def test_narrow_backward_clamp_routes_large_drop_to_retry():
    # Small <= 25 L jitter still clamps for monotonicity
    assert reconcile_meter_reading(1334, 1, 7, previous_reading_m3=1334.190, pointer_0001=5) == 1334.190
    # Large -70 L backward misread must NOT be silently clamped to prev
    dropped = reconcile_meter_reading(1334, 1, 2, previous_reading_m3=1334.190, pointer_0001=0)
    assert dropped == 1334.120
    assert not validate_reading_plausibility(dropped, "high", 1334.190, elapsed_hours=4.0).accepted


def test_pass2_failure_preserves_pass1_and_budget_check(tmp_path: Path):
    import json

    meter_jpeg = _make_synthetic_sensus820_jpeg(1.448, 4.48, 4.80)

    class _Pass2FailingOCR:
        def __init__(self):
            self.calls = 0

        async def read_meter_image(self, *args, **kwargs):
            self.calls += 1
            if self.calls == 1:
                # Major dial mismatch vs CV (x0,01=9 vs CV 4) -> triggers Pass 2
                return OCRReadingResult(
                    1334, 1, 9, 1334.190, "high", '{"digital_m3":1334}', pointer_0001=0
                )
            raise RuntimeError("Vision LLM timeout on pass 2")

    ocr = _Pass2FailingOCR()
    app = create_app(settings=Settings(data_dir=tmp_path / "p2fail"), ocr_client=ocr)
    client = TestClient(app)
    client.post(
        "/api/meter/calibration",
        json={"baseline_m3": 1334.137, "rotate_deg": 0, "center_crop_margin": 0.0},
    )
    res = client.post(
        "/api/meter/ingest",
        files={"image": ("meter.jpg", meter_jpeg, "image/jpeg")},
    )
    assert res.status_code == 200
    assert ocr.calls == 2
    assert res.json()["status"] == "ok"
    assert res.json()["reading"]["reading_m3"] == 1334.190
    cv_meta = json.loads(res.json()["reading"]["cv_verification"])
    assert "pass2_error" in cv_meta

    # Exhausted total budget (< 10s) skips Pass 2 even on plausibility failure
    dummy_low_budget = DummyVisionOCR(
        OCRReadingResult(1834, 1, 9, 1834.190, "high", '{"digital_m3":1834}', pointer_0001=0)
    )
    app_low = create_app(
        settings=Settings(data_dir=tmp_path / "lowb", llm_total_budget_seconds=5.0),
        ocr_client=dummy_low_budget,
    )
    client_low = TestClient(app_low)
    client_low.post("/api/meter/calibration", json={"baseline_m3": 1334.137})
    res_low = client_low.post(
        "/api/meter/ingest",
        files={"image": ("meter.jpg", _make_test_jpeg(), "image/jpeg")},
    )
    assert res_low.status_code == 200
    assert res_low.json()["status"] == "quarantined"
    assert dummy_low_budget.calls == 1


def test_capture_id_persistence_concurrent_lock_and_validation(tmp_path: Path):
    import asyncio
    import httpx

    class _SlowOCR:
        def __init__(self):
            self.calls = 0

        async def read_meter_image(self, *args, **kwargs):
            self.calls += 1
            await asyncio.sleep(0.05)
            return OCRReadingResult(1330, 5, 2, 1330.520, "high", '{"digital_m3":1330}')

    ocr = _SlowOCR()
    app = create_app(settings=Settings(data_dir=tmp_path), ocr_client=ocr)
    client = TestClient(app)
    jpeg = _make_test_jpeg()

    # Header sanitization & telemetry bounds
    assert client.post(
        "/api/meter/ingest",
        files={"image": ("m.jpg", jpeg, "image/jpeg")},
        headers={"X-Capture-Id": "bad id!"},
    ).status_code == 400
    assert client.post(
        "/api/meter/ingest",
        files={"image": ("m.jpg", jpeg, "image/jpeg")},
        data={"battery_percent": "150"},
    ).status_code == 422
    assert client.post(
        "/api/meter/ingest",
        files={"image": ("m.jpg", jpeg, "image/jpeg")},
        data={"power_mode": "solar"},
    ).status_code == 422

    # Concurrent retries with same X-Capture-Id serialize cleanly with zero lock-pop race
    async def _run_concurrent():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
            tasks = [
                ac.post(
                    "/api/meter/ingest",
                    files={"image": ("m.jpg", jpeg, "image/jpeg")},
                    headers={"X-Capture-Id": "concurrent-wake-1"},
                )
                for _ in range(3)
            ]
            return await asyncio.gather(*tasks)

    responses = asyncio.run(_run_concurrent())
    assert all(r.status_code == 200 for r in responses)
    ids = {r.json()["reading"]["id"] for r in responses}
    assert len(ids) == 1
    assert ocr.calls == 1
    assert app.state.inflight_captures == {}

    # Clear in-memory LRU (simulating container restart) -> SQLite capture_id deduplicates!
    app.state.recent_captures.clear()
    r_after_restart = client.post(
        "/api/meter/ingest",
        files={"image": ("m.jpg", jpeg, "image/jpeg")},
        headers={"X-Capture-Id": "concurrent-wake-1"},
    )
    assert r_after_restart.status_code == 200
    assert r_after_restart.json()["reading"]["id"] == next(iter(ids))
    assert ocr.calls == 1


def test_manual_baseline_flow_guard_and_headers(tmp_path: Path):
    from app.pointer_cv import _signed_angle_diff_deg
    import app.image_processing as img_proc

    # Signed circular angle diff wrap safety
    assert abs(_signed_angle_diff_deg(-179.0, 159.2) - 21.8) < 1e-6

    # Decompression pixel-count guard
    orig_max = img_proc.MAX_DECODED_IMAGE_PIXELS
    try:
        img_proc.MAX_DECODED_IMAGE_PIXELS = 100
        try:
            img_proc.preprocess_meter_image(_make_test_jpeg(), {})
            assert False, "Expected ValueError for oversized image dimensions"
        except ValueError as exc:
            assert "pixel count" in str(exc)
    finally:
        img_proc.MAX_DECODED_IMAGE_PIXELS = orig_max

    app = create_app(settings=Settings(data_dir=tmp_path / "hdr"))
    client = TestClient(app)
    db = app.state.db

    # Security headers and led_color_rgb control on /setup (no leak controls)
    setup_res = client.get("/setup")
    assert setup_res.status_code == 200
    assert setup_res.headers.get("x-content-type-options") == "nosniff"
    assert setup_res.headers.get("x-frame-options") == "DENY"
    assert "content-security-policy" in {k.lower() for k in setup_res.headers.keys()}
    assert "led_color_rgb" in setup_res.text
    assert "continuous_leak_lph" not in setup_res.text

    # First quarantined automatic event with no accepted reading: last_updated is None
    db.insert_reading(
        0.0, 0, 0, 0, confidence="unreadable", source="automatic", accepted=False
    )
    uninit = client.get("/api/ha/status").json()
    assert uninit["last_updated"] is None
    assert uninit["last_seen"] is not None
    assert "leak_detected" not in uninit

    # Automatic readings 1h apart (+5 L) establish flow_rate_lph == 5.0
    t0 = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)
    for i in range(2):
        val = round(1330.000 + i * 0.005, 3)
        dig, p01, p001, p0001 = decompose_reading_m3(val)
        db.insert_reading(
            val, dig, p01, p001, pointer_0001=p0001, source="automatic", created_at=t0 + timedelta(hours=i)
        )
    summary_1h = db.compute_telemetry_summary()
    assert summary_1h["flow_rate_lph"] == 5.0
    assert "leak_detected" not in summary_1h

    # Manual baseline adjustment +0.050 m³ shortly after automatic read must NOT spike flow_rate_lph
    db.update_calibration_and_baseline({}, baseline_m3=1330.080)
    summary_after_manual = db.compute_telemetry_summary()
    assert summary_after_manual["reading_m3"] == 1330.080
    assert summary_after_manual["flow_rate_lph"] == 5.0
    assert "leak_detected" not in summary_after_manual


def test_default_calibration_values(tmp_path: Path):
    app = create_app(settings=Settings(data_dir=tmp_path))
    client = TestClient(app)

    calib = client.get("/api/meter/calibration").json()
    assert calib["wake_interval_minutes"] == 180
    assert calib["daily_threshold_m3"] == 4.5
    assert calib["max_flow_m3h"] == 3.0
    assert "continuous_leak_lph" not in calib


def _reading(value: float, confidence: str = "high") -> OCRReadingResult:
    dig, p01, p001, p0001 = decompose_reading_m3(value)
    return OCRReadingResult(
        dig, p01, p001, value, confidence, f'{{"reading":{value}}}', pointer_0001=p0001
    )


class _MeterSimulator:
    """Posts one photo per simulated wakeup, with the Vision LLM answers given for that photo."""

    def __init__(self, data_dir: Path, baseline: float) -> None:
        self.answers: list = []
        self.calls = 0
        self.app = create_app(settings=Settings(data_dir=data_dir), ocr_client=self)
        self.client = TestClient(self.app)
        self.db = self.app.state.db
        res = self.client.post("/api/meter/calibration", json={"baseline_m3": baseline})
        assert res.status_code == 200

    async def read_meter_image(self, *args, **kwargs) -> OCRReadingResult:
        self.calls += 1
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def age(self, hours: float) -> None:
        with self.db._connect() as conn:
            for row in conn.execute("SELECT id, created_at FROM readings").fetchall():
                older = datetime.fromisoformat(row["created_at"]) - timedelta(hours=hours)
                conn.execute(
                    "UPDATE readings SET created_at = ? WHERE id = ?", (older.isoformat(), row["id"])
                )

    def wake(self, *answers, hours: float = 3.0) -> dict:
        self.age(hours)
        self.answers = [_reading(a) if isinstance(a, float) else a for a in answers]
        self.calls = 0
        res = self.client.post(
            "/api/meter/ingest", files={"image": ("m.jpg", _make_test_jpeg(), "image/jpeg")}
        )
        assert res.status_code == 200
        return res.json()

    @property
    def total(self) -> float:
        return self.client.get("/api/ha/status").json()["reading_m3"]


def test_large_jump_needs_two_agreeing_passes(tmp_path: Path):
    sim = _MeterSimulator(tmp_path, baseline=1333.100)

    # Everyday usage is accepted on a single pass
    assert sim.wake(1333.400)["status"] == "ok"
    assert sim.calls == 1

    # One misread roller digit is within the 9 m³ / 3 h physical limit, but pass 2 corrects it
    assert sim.wake(1338.450, 1333.450)["status"] == "ok"
    assert (sim.calls, sim.total) == (2, 1333.450)

    # Passes that disagree on a large jump, or a failed second pass, must not advance the total
    unconfirmed = sim.wake(1338.480, 1336.480)
    assert unconfirmed["status"] == "quarantined"
    assert unconfirmed["reading"]["rejection_reason"].startswith("unconfirmed_jump")
    unverified = sim.wake(1338.500, RuntimeError("timeout"))
    assert unverified["status"] == "quarantined"
    assert unverified["reading"]["rejection_reason"].startswith("unverified_jump")
    assert sim.total == 1333.450

    # Genuine high usage confirmed by both passes is accepted
    assert sim.wake(1334.650, 1334.651)["status"] == "ok"
    assert sim.total == 1334.651


def test_failing_second_pass_cannot_block_genuine_usage_forever(tmp_path: Path):
    sim = _MeterSimulator(tmp_path, baseline=1333.100)
    assert sim.wake(1333.700, RuntimeError("timeout"))["status"] == "quarantined"
    # The next photo independently agrees, so it counts as the confirmation
    assert sim.wake(1333.760, RuntimeError("timeout"))["status"] == "ok"
    assert sim.total == 1333.760


def test_turning_roller_cannot_add_a_phantom_cubic_meter(tmp_path: Path):
    sim = _MeterSimulator(tmp_path, baseline=1334.700)
    # True 1334.950: the roller already shows 1335, and every pass reads it the same way
    res = sim.wake(1335.950, 1335.950)
    assert res["status"] == "quarantined"
    assert res["reading"]["rejection_reason"].startswith("ambiguous_rollover")
    assert sim.wake(1335.050)["status"] == "ok"
    assert sim.total == 1335.050


def test_accepted_misread_recovers_automatically(tmp_path: Path):
    sim = _MeterSimulator(tmp_path, baseline=1333.100)
    assert sim.wake(1333.150)["status"] == "ok"
    # Both passes make the same mistake, so the misread gets through
    assert sim.wake(1338.200, 1338.200)["status"] == "ok"

    assert sim.wake(1333.250, 1333.250)["status"] == "quarantined"
    assert sim.wake(RuntimeError("LLM offline"))["status"] == "ocr_failed_telemetry_saved"
    assert sim.wake(1333.300, 1333.300)["status"] == "quarantined"
    assert sim.total == 1338.200

    # Third agreeing photo outvotes the one misread; an unrelated LLM outage does not reset the count
    recovered = sim.wake(1333.350, 1333.350)
    assert recovered["status"] == "ok"
    assert recovered["reading"]["reading_m3"] == 1333.350
    assert sim.total == 1333.350
    ha = sim.client.get("/api/ha/status").json()
    assert ha["last_ocr_status"] == "ok"
    assert ha["delta_24h_m3"] < 1.0  # the phantom 5 m³ no longer counts as usage
    history = sim.client.get("/api/meter/history").json()["readings"]
    superseded = [r for r in history if (r["rejection_reason"] or "").startswith("superseded_misread")]
    assert [(r["reading_m3"], bool(r["accepted"])) for r in superseded] == [(1338.200, False)]

    assert sim.wake(1333.400)["status"] == "ok"


def test_recovery_refuses_weak_or_contradicting_evidence(tmp_path: Path):
    def quarantined(sim: _MeterSimulator, value: float, hours: float = 3.0) -> bool:
        return sim.wake(value, value, hours=hours)["status"] == "quarantined"

    # Photos that disagree with each other never add up
    sim = _MeterSimulator(tmp_path / "scatter", baseline=1333.100)
    assert sim.wake(1338.200, 1338.200)["status"] == "ok"
    for value in (1333.250, 1336.300, 1333.350, 1335.400, 1333.450):
        assert quarantined(sim, value)

    # Three photos within minutes share the same glare or droplet
    sim = _MeterSimulator(tmp_path / "burst", baseline=1333.100)
    assert sim.wake(1338.200, 1338.200)["status"] == "ok"
    for value in (1333.250, 1333.251, 1333.252, 1333.253):
        assert quarantined(sim, value, hours=0.05)

    # A series of good readings is not discarded for an equally short series of misreads
    sim = _MeterSimulator(tmp_path / "majority", baseline=1333.100)
    for value in (1333.400, 1333.500, 1333.600):
        assert sim.wake(value)["status"] == "ok"
    for value in (1333.200, 1333.210, 1333.220):
        assert quarantined(sim, value)

    # A manual baseline always wins
    sim = _MeterSimulator(tmp_path / "manual", baseline=1338.200)
    for value in (1333.250, 1333.300, 1333.350, 1333.400):
        assert quarantined(sim, value)

    # A drop of 10% or more would look like a meter reset to Home Assistant
    sim = _MeterSimulator(tmp_path / "reset", baseline=20.100)
    assert sim.wake(24.200, 24.200)["status"] == "ok"
    for value in (20.200, 20.250, 20.300, 20.350):
        assert quarantined(sim, value)
    assert sim.total == 24.200


def test_reasoning_budget_warning(tmp_path: Path, caplog):
    def warned(effort: str, tokens: int) -> bool:
        caplog.clear()
        Settings(data_dir=tmp_path, llm_reasoning_effort=effort, llm_max_completion_tokens=tokens)
        return "LLM_MAX_COMPLETION_TOKENS" in caplog.text

    assert warned("medium", 1024)
    assert warned("low", 1024)
    assert not warned("medium", 4096)
    assert not warned("low", 2048)
    assert not warned("none", 1024)
