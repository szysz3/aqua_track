import sys
import types
from pathlib import Path

# Make water_meter_reader importable cleanly in tests
EDGE_DIR = Path(__file__).resolve().parent.parent
if str(EDGE_DIR) not in sys.path:
    sys.path.insert(0, str(EDGE_DIR))

import battery_telemetry
import capture_and_push
import led


class _FakeSMBus:
    def __init__(self, fw_id: int = 0x37, power_mode: int = 2, alarm_regs=None) -> None:
        self.fw_id = fw_id
        self.power_mode = power_mode
        self.alarm_regs = alarm_regs or {
            battery_telemetry.REG_CONF_SECOND_ALARM1: 0x00,
            battery_telemetry.REG_CONF_MINUTE_ALARM1: 0x00,
            battery_telemetry.REG_CONF_HOUR_ALARM1: 0x04,
            battery_telemetry.REG_CONF_DAY_ALARM1: 0x80,
        }
        self.writes = []
        self.closed = False

    def read_byte_data(self, addr: int, reg: int) -> int:
        if reg == battery_telemetry.REG_FIRMWARE_ID:
            return self.fw_id
        if reg == battery_telemetry.REG_VOLTAGE_IN_I:
            return 5 if self.power_mode == 0 else 3
        if reg == battery_telemetry.REG_VOLTAGE_IN_D:
            return 5 if self.power_mode == 0 else 85
        if reg == battery_telemetry.REG_POWER_MODE:
            return self.power_mode
        if reg in self.alarm_regs:
            return self.alarm_regs[reg]
        return 0

    def read_word_data(self, addr: int, reg: int) -> int:
        # 12.50 °C -> msb=12 (0x0C), lsb=0.5/0.125=4 -> 4<<5=0x80 => word = 0x800C
        return 0x800C

    def write_byte_data(self, addr: int, reg: int, val: int) -> None:
        self.writes.append((addr, reg, val))

    def close(self) -> None:
        self.closed = True


def test_wittypi_l3v7_register_configuration(monkeypatch):
    fake_bus = _FakeSMBus(fw_id=0x37)
    fake_mod = types.SimpleNamespace(SMBus=lambda bus_num: fake_bus)
    monkeypatch.setitem(sys.modules, "smbus2", fake_mod)

    ok = battery_telemetry.configure_wittypi_low_power(low_voltage_cutoff=3.2)
    assert ok is True
    assert fake_bus.closed is True

    written = {reg: val for _, reg, val in fake_bus.writes}
    assert written[battery_telemetry.REG_CONF_BLINK_LED] == 0
    assert written[battery_telemetry.REG_CONF_DUMMY_LOAD] == 0
    assert written[battery_telemetry.REG_CONF_PULSE_INTERVAL] == 20
    assert written[battery_telemetry.REG_CONF_LOW_VOLTAGE] == 32
    # Critical L3V7 check: REG 22 is binary 0/1 (not 37!)
    assert written[battery_telemetry.REG_CONF_RECOVERY_VOLTAGE] == 0


def test_wittypi_standard_register_configuration(monkeypatch):
    fake_bus = _FakeSMBus(fw_id=0x26)
    fake_mod = types.SimpleNamespace(SMBus=lambda bus_num: fake_bus)
    monkeypatch.setitem(sys.modules, "smbus2", fake_mod)

    ok = battery_telemetry.configure_wittypi_low_power(
        low_voltage_cutoff=3.2, recovery_voltage=3.7
    )
    assert ok is True
    written = {reg: val for _, reg, val in fake_bus.writes}
    assert written[battery_telemetry.REG_CONF_RECOVERY_VOLTAGE] == 37


def test_wittypi_read_telemetry_and_lm75b(monkeypatch):
    fake_bus = _FakeSMBus(fw_id=0x37)
    fake_mod = types.SimpleNamespace(SMBus=lambda bus_num: fake_bus)
    monkeypatch.setitem(sys.modules, "smbus2", fake_mod)

    status = battery_telemetry.read_battery_status()
    assert status.source == "wittypi4_l3v7"
    assert status.firmware_id == 0x37
    assert status.power_mode == "battery"
    assert status.voltage == 3.85
    assert status.percent is not None and 70.0 <= status.percent <= 90.0
    assert status.temperature_c == 12.5


def test_neopixel_direct_rpi_ws281x_driver(monkeypatch):
    class _FakePixelStrip:
        def __init__(self, num, pin, freq_hz, dma, invert, brightness, channel, strip_type):
            self.num = num
            self.pin = pin
            self.brightness = brightness
            self.pixels = [0] * num
            self.begun = False
            self.show_calls = 0

        def begin(self):
            self.begun = True

        def setBrightness(self, b):
            self.brightness = b

        def setPixelColor(self, i, color):
            self.pixels[i] = color

        def show(self):
            self.show_calls += 1

    fake_ws281x = types.SimpleNamespace(
        PixelStrip=_FakePixelStrip,
        Color=lambda r, g, b: (r << 16) | (g << 8) | b,
        WS2811_STRIP_GRB=1050624,
    )
    monkeypatch.setitem(sys.modules, "rpi_ws281x", fake_ws281x)

    ctrl = led.NeoPixelController(brightness=0.22)
    assert ctrl.available is True
    assert ctrl.backend == "rpi_ws281x"
    assert ctrl._strip.begun is True

    ctrl.illuminate(active_indices=[1, 2, 14], color=(255, 200, 160), brightness=0.30)
    expected_color = (255 << 16) | (200 << 8) | 160
    assert ctrl._strip.pixels[1] == expected_color
    assert ctrl._strip.pixels[2] == expected_color
    assert ctrl._strip.pixels[14] == expected_color
    assert ctrl._strip.pixels[0] == 0

    ctrl.close()
    assert ctrl.available is False


def test_resolve_wittypi_dir_via_env(tmp_path: Path, monkeypatch):
    wp = tmp_path / "wittypi"
    wp.mkdir()
    monkeypatch.setenv("WITTYPI_DIR", str(wp))
    assert capture_and_push.resolve_wittypi_dir() == wp


def test_wittypi_startup_alarm_cleared_vs_armed(monkeypatch):
    # Cleared to 0x00 (Witty Pi clear_startup_time) MUST report False!
    cleared = _FakeSMBus(
        alarm_regs={
            battery_telemetry.REG_CONF_SECOND_ALARM1: 0x00,
            battery_telemetry.REG_CONF_MINUTE_ALARM1: 0x00,
            battery_telemetry.REG_CONF_HOUR_ALARM1: 0x00,
            battery_telemetry.REG_CONF_DAY_ALARM1: 0x00,
        }
    )
    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=lambda _: cleared))
    assert battery_telemetry.is_wittypi_startup_alarm_set() is False

    # All 0xFF (unprogrammed EEPROM) and all 0x80 (all wildcards) MUST report False
    for fill in (0xFF, 0x80):
        bus = _FakeSMBus(
            alarm_regs={
                battery_telemetry.REG_CONF_SECOND_ALARM1: fill,
                battery_telemetry.REG_CONF_MINUTE_ALARM1: fill,
                battery_telemetry.REG_CONF_HOUR_ALARM1: fill,
                battery_telemetry.REG_CONF_DAY_ALARM1: fill,
            }
        )
        monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=lambda _: bus))
        assert battery_telemetry.is_wittypi_startup_alarm_set() is False

    # Daily 04:00:00 (wildcard day 0x80) and specific day 15 00:00:00 MUST report True
    daily = _FakeSMBus(
        alarm_regs={
            battery_telemetry.REG_CONF_SECOND_ALARM1: 0x00,
            battery_telemetry.REG_CONF_MINUTE_ALARM1: 0x00,
            battery_telemetry.REG_CONF_HOUR_ALARM1: 0x04,
            battery_telemetry.REG_CONF_DAY_ALARM1: 0x80,
        }
    )
    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=lambda _: daily))
    assert battery_telemetry.is_wittypi_startup_alarm_set() is True

    dated = _FakeSMBus(
        alarm_regs={
            battery_telemetry.REG_CONF_SECOND_ALARM1: 0x00,
            battery_telemetry.REG_CONF_MINUTE_ALARM1: 0x00,
            battery_telemetry.REG_CONF_HOUR_ALARM1: 0x00,
            battery_telemetry.REG_CONF_DAY_ALARM1: 0x15,
        }
    )
    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=lambda _: dated))
    assert battery_telemetry.is_wittypi_startup_alarm_set() is True

    # Missing HAT (fw_id=0xFF) returns None
    missing = _FakeSMBus(fw_id=0xFF)
    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=lambda _: missing))
    assert battery_telemetry.is_wittypi_startup_alarm_set() is None


def test_wittypi_l3v7_usb_power_mode(monkeypatch):
    usb_bus = _FakeSMBus(fw_id=0x37, power_mode=0)
    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=lambda _: usb_bus))
    status = battery_telemetry.read_battery_status()
    assert status.power_mode == "usb_5v"
    assert status.percent is None
    assert status.voltage == 5.05


def test_sync_wittypi_schedule_updates_managed_and_respects_custom(tmp_path: Path, monkeypatch):
    wp = tmp_path / "wittypi"
    wp.mkdir()
    run_script = wp / "runScript.sh"
    run_script.write_text("#!/bin/sh\nexit 0\n")
    sched = wp / "schedule.wpi"
    sched.write_text("# Managed by AquaTrack (wake_interval_minutes=240)\nON M2 WAIT\nOFF H3 M58\n")

    monkeypatch.setenv("WITTYPI_DIR", str(wp))
    monkeypatch.setattr(capture_and_push, "wait_for_wittypi_alarm_ready", lambda **kw: None)
    ran = []
    monkeypatch.setattr(
        capture_and_push.subprocess,
        "run",
        lambda cmd, **kw: ran.append(cmd),
    )

    capture_and_push.sync_wittypi_schedule_if_changed(240, 60)
    updated = sched.read_text()
    assert "wake_interval_minutes=60" in updated
    assert "OFF   M58" in updated
    assert len(ran) == 1

    # Custom user-authored schedule must NOT be overwritten
    sched.write_text("# Custom morning/evening schedule\nON M5\nOFF H11 M55\n")
    capture_and_push.sync_wittypi_schedule_if_changed(60, 120)
    assert "Custom morning/evening schedule" in sched.read_text()
    assert len(ran) == 1


def test_post_multipart_ingest_api_key_and_no_retry_on_4xx(monkeypatch):
    import io
    import urllib.error

    seen_headers = []
    calls = {"n": 0}

    def fake_urlopen_401(req, timeout=None):
        calls["n"] += 1
        seen_headers.append(dict(req.header_items()))
        raise urllib.error.HTTPError(
            req.full_url, 401, "Unauthorized", {}, io.BytesIO(b'{"detail":"bad key"}')
        )

    monkeypatch.setattr(capture_and_push.urllib.request, "urlopen", fake_urlopen_401)
    monkeypatch.setattr(capture_and_push.time, "sleep", lambda _: None)

    try:
        capture_and_push.post_multipart_ingest(
            "http://127.0.0.1:8080/api/meter/ingest",
            b"\xff\xd8\xff",
            3.9,
            80.0,
            api_key="my-secret",
            retries=2,
        )
        assert False, "Expected RuntimeError on HTTP 401"
    except RuntimeError as exc:
        assert "401" in str(exc)

    # Must NOT retry HTTP 401 (only 1 attempt) and must send X-API-Key
    assert calls["n"] == 1
    assert seen_headers[0].get("X-api-key") == "my-secret"


def test_load_edge_config_cli_override_beats_env(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(capture_and_push, "CONFIG_PATH", tmp_path / "edge_config.json")
    monkeypatch.setenv("AQUATRACK_BACKEND_URL", "http://10.0.0.1:8080/api/meter/ingest")
    cfg = capture_and_push.load_edge_config(
        backend_url_override="http://10.0.0.99:8081/api/meter/ingest"
    )
    assert cfg["backend_url"] == "http://10.0.0.99:8081/api/meter/ingest"


def test_self_test_fails_when_alarm1_unarmed(tmp_path: Path, monkeypatch):
    wp = tmp_path / "wittypi"
    wp.mkdir()
    monkeypatch.setenv("WITTYPI_DIR", str(wp))
    cleared = _FakeSMBus(
        alarm_regs={
            battery_telemetry.REG_CONF_SECOND_ALARM1: 0x00,
            battery_telemetry.REG_CONF_MINUTE_ALARM1: 0x00,
            battery_telemetry.REG_CONF_HOUR_ALARM1: 0x00,
            battery_telemetry.REG_CONF_DAY_ALARM1: 0x00,
        }
    )
    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=lambda _: cleared))

    class _FakeLeds:
        available = True
        backend = "rpi_ws281x"
        pin_num = 18
        init_error = None
        def illuminate(self, **kw): pass
        def off(self): pass

    class _FakeResp:
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def read(self): return b'{"status":"ok","has_api_key":true,"auth_enabled":false}'

    monkeypatch.setattr(capture_and_push.urllib.request, "urlopen", lambda *a, **kw: _FakeResp())
    monkeypatch.setattr(capture_and_push.time, "sleep", lambda _: None)
    monkeypatch.setattr(capture_and_push.shutil, "which", lambda name: "/usr/bin/rpicam-jpeg")

    rc = capture_and_push.run_self_test(
        {"backend_url": "http://127.0.0.1:8080/api/meter/ingest"},
        _FakeLeds(),
        allow_no_wittypi=False,
    )
    assert rc == 1


def test_watchdog_timeout_is_base_exception_and_aborts_retries(monkeypatch):
    assert issubclass(capture_and_push.WatchdogTimeoutError, BaseException)
    assert not issubclass(capture_and_push.WatchdogTimeoutError, Exception)

    calls = {"n": 0}

    def fake_urlopen_watchdog(req, timeout=None):
        calls["n"] += 1
        raise capture_and_push.WatchdogTimeoutError("Hard 85s runtime watchdog expired")

    monkeypatch.setattr(capture_and_push.urllib.request, "urlopen", fake_urlopen_watchdog)
    monkeypatch.setattr(capture_and_push.time, "sleep", lambda _: None)

    try:
        capture_and_push.post_multipart_ingest(
            "http://127.0.0.1:8080/api/meter/ingest",
            b"\xff\xd8\xff",
            3.9,
            80.0,
            retries=2,
        )
        assert False, "Expected WatchdogTimeoutError to propagate immediately"
    except capture_and_push.WatchdogTimeoutError:
        pass

    assert calls["n"] == 1


def test_alarm1_rejects_0xff_and_detects_stale_past_alarm(monkeypatch):
    from datetime import datetime

    # Partial 0xFF (unprogrammed day register) must report False
    bad_day = _FakeSMBus(
        alarm_regs={
            battery_telemetry.REG_CONF_SECOND_ALARM1: 0x00,
            battery_telemetry.REG_CONF_MINUTE_ALARM1: 0x00,
            battery_telemetry.REG_CONF_HOUR_ALARM1: 0x04,
            battery_telemetry.REG_CONF_DAY_ALARM1: 0xFF,
        }
    )
    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=lambda _: bad_day))
    assert battery_telemetry.is_wittypi_startup_alarm_set() is False

    # Stale ALARM1 from the wakeup that just fired (day=02 08:00:00 vs now day=02 08:00:25)
    stale_alarm = _FakeSMBus(
        alarm_regs={
            battery_telemetry.REG_CONF_SECOND_ALARM1: 0x00,
            battery_telemetry.REG_CONF_MINUTE_ALARM1: 0x00,
            battery_telemetry.REG_CONF_HOUR_ALARM1: 0x08,
            battery_telemetry.REG_CONF_DAY_ALARM1: 0x02,
        }
    )
    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=lambda _: stale_alarm))
    now = datetime(2026, 12, 2, 8, 0, 25)
    assert battery_telemetry.is_wittypi_startup_alarm_set(require_future=True, now=now) is False

    # Future ALARM1 (day=02 12:00:00 vs now day=02 08:00:25) must report True
    future_alarm = _FakeSMBus(
        alarm_regs={
            battery_telemetry.REG_CONF_SECOND_ALARM1: 0x00,
            battery_telemetry.REG_CONF_MINUTE_ALARM1: 0x00,
            battery_telemetry.REG_CONF_HOUR_ALARM1: 0x12,
            battery_telemetry.REG_CONF_DAY_ALARM1: 0x02,
        }
    )
    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=lambda _: future_alarm))
    assert battery_telemetry.is_wittypi_startup_alarm_set(require_future=True, now=now) is True


def test_sync_schedule_checks_schedule_wpi_ground_truth_and_handles_failure(tmp_path: Path, monkeypatch):
    wp = tmp_path / "wittypi"
    wp.mkdir()
    run_script = wp / "runScript.sh"
    run_script.write_text("#!/bin/sh\nexit 0\n")
    sched = wp / "schedule.wpi"
    sched.write_text("# Managed by AquaTrack (wake_interval_minutes=240)\nON M2 WAIT\nOFF H3 M58\n")

    monkeypatch.setenv("WITTYPI_DIR", str(wp))
    monkeypatch.setattr(capture_and_push, "wait_for_wittypi_alarm_ready", lambda **kw: None)

    ran = []
    monkeypatch.setattr(
        capture_and_push.subprocess,
        "run",
        lambda cmd, **kw: (ran.append(cmd), types.SimpleNamespace(returncode=0))[1],
    )

    # Even when edge_config old_wake already equals new_wake (60 == 60), schedule.wpi still has 240 -> MUST sync!
    assert capture_and_push.sync_wittypi_schedule_if_changed(60, 60) is True
    assert "wake_interval_minutes=60" in sched.read_text()
    assert len(ran) == 1

    # Non-zero exit from runScript.sh returns False so caller does not mark interval as synced
    monkeypatch.setattr(
        capture_and_push.subprocess,
        "run",
        lambda cmd, **kw: types.SimpleNamespace(returncode=1),
    )
    assert capture_and_push.sync_wittypi_schedule_if_changed(60, 120) is False


def test_save_edge_config_secret_hygiene_and_capture_id_retry(tmp_path: Path, monkeypatch):
    import io
    import json
    import os
    import stat
    import urllib.error

    cfg_path = tmp_path / "edge_config.json"
    monkeypatch.setattr(capture_and_push, "CONFIG_PATH", cfg_path)

    # Env-provided api_key must NOT be written into edge_config.json
    capture_and_push.save_edge_config(
        {"backend_url": "http://10.0.0.1:8080/api/meter/ingest", "api_key": "env-secret"},
        persist_api_key=False,
    )
    saved = json.loads(cfg_path.read_text())
    assert "api_key" not in saved

    # Explicit CLI api_key write uses 0600 permissions
    capture_and_push.save_edge_config(
        {"backend_url": "http://10.0.0.1:8080/api/meter/ingest", "api_key": "cli-secret"},
        persist_api_key=True,
    )
    mode = stat.S_IMODE(os.stat(cfg_path).st_mode)
    assert mode == 0o600

    # Retried POST sends the exact same X-Capture-Id header across attempts
    seen_ids = []

    class _OkResp:
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def read(self): return b'{"status":"ok"}'

    def fake_flaky_urlopen(req, timeout=None):
        headers = {k.lower(): v for k, v in req.header_items()}
        seen_ids.append(headers.get("x-capture-id"))
        if len(seen_ids) == 1:
            raise urllib.error.HTTPError(
                req.full_url, 503, "Unavailable", {}, io.BytesIO(b"busy")
            )
        return _OkResp()

    monkeypatch.setattr(capture_and_push.urllib.request, "urlopen", fake_flaky_urlopen)
    monkeypatch.setattr(capture_and_push.time, "sleep", lambda _: None)

    resp = capture_and_push.post_multipart_ingest(
        "http://127.0.0.1:8080/api/meter/ingest",
        b"\xff\xd8\xff",
        3.9,
        80.0,
        retries=1,
    )
    assert resp["status"] == "ok"
    assert len(seen_ids) == 2 and seen_ids[0] and seen_ids[0] == seen_ids[1]


def test_alarm1_rejects_stale_previous_day_and_handles_month_roll(monkeypatch):
    from datetime import datetime

    # Stale ALARM1 from yesterday (day=14 12:00 vs now day=15 10:00) would sleep ~30 days!
    yesterday_alarm = _FakeSMBus(
        alarm_regs={
            battery_telemetry.REG_CONF_SECOND_ALARM1: 0x00,
            battery_telemetry.REG_CONF_MINUTE_ALARM1: 0x00,
            battery_telemetry.REG_CONF_HOUR_ALARM1: 0x12,
            battery_telemetry.REG_CONF_DAY_ALARM1: 0x14,
        }
    )
    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=lambda _: yesterday_alarm))
    now_dec15 = datetime(2026, 12, 15, 10, 0, 0)
    assert battery_telemetry.is_wittypi_startup_alarm_set(require_future=True, now=now_dec15) is False
    # Custom monthly schedules can opt out by passing max_future_days=None
    assert (
        battery_telemetry.is_wittypi_startup_alarm_set(
            require_future=True, now=now_dec15, max_future_days=None
        )
        is True
    )

    # Month rollover (Dec 31 23:00 -> Jan 01 03:00 = 4h ahead) must report True
    rollover_alarm = _FakeSMBus(
        alarm_regs={
            battery_telemetry.REG_CONF_SECOND_ALARM1: 0x00,
            battery_telemetry.REG_CONF_MINUTE_ALARM1: 0x00,
            battery_telemetry.REG_CONF_HOUR_ALARM1: 0x03,
            battery_telemetry.REG_CONF_DAY_ALARM1: 0x01,
        }
    )
    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=lambda _: rollover_alarm))
    now_dec31 = datetime(2026, 12, 31, 23, 0, 0)
    assert battery_telemetry.is_wittypi_startup_alarm_set(require_future=True, now=now_dec31) is True


def test_sync_schedule_atomic_write_and_rpicam_awb_fallback(tmp_path: Path, monkeypatch):
    wp = tmp_path / "wittypi"
    wp.mkdir()
    (wp / "runScript.sh").write_text("#!/bin/sh\nexit 0\n")
    sched = wp / "schedule.wpi"
    sched.write_text("# Managed by AquaTrack (wake_interval_minutes=240)\nON M2 WAIT\nOFF H3 M58\n")
    monkeypatch.setenv("WITTYPI_DIR", str(wp))
    monkeypatch.setattr(capture_and_push, "wait_for_wittypi_alarm_ready", lambda **kw: None)
    monkeypatch.setattr(
        capture_and_push.subprocess,
        "run",
        lambda cmd, **kw: types.SimpleNamespace(returncode=0),
    )

    assert capture_and_push.sync_wittypi_schedule_if_changed(240, 120) is True
    assert "wake_interval_minutes=120" in sched.read_text()
    assert not list(wp.glob(".schedule.*.tmp"))

    # Verify rpicam-jpeg fallback forwards --awb indoor
    captured_cmds = []
    monkeypatch.setitem(sys.modules, "picamera2", None)
    monkeypatch.setattr(capture_and_push.shutil, "which", lambda name: "/usr/bin/rpicam-jpeg" if name == "rpicam-jpeg" else None)
    monkeypatch.setattr(capture_and_push.time, "sleep", lambda _: None)

    def fake_run(cmd, **kw):
        captured_cmds.append(cmd)
        return types.SimpleNamespace(stdout=b"\xff\xd8\xff", returncode=0)

    monkeypatch.setattr(capture_and_push.subprocess, "run", fake_run)

    class _NoLeds:
        available = True
        init_error = None
        def illuminate(self, **kw): pass
        def off(self): pass

    out = capture_and_push.capture_still_jpeg({"awb_mode": "indoor"}, _NoLeds())
    assert out == b"\xff\xd8\xff"
    assert "--awb" in captured_cmds[0] and "indoor" in captured_cmds[0]


def test_default_wake_interval_is_180_minutes_and_formats_h2_m58(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(capture_and_push, "CONFIG_PATH", tmp_path / "missing_edge_config.json")
    cfg = capture_and_push.load_edge_config()
    assert cfg["wake_interval_minutes"] == 180

    wp = tmp_path / "wittypi"
    wp.mkdir()
    (wp / "runScript.sh").write_text("#!/bin/sh\nexit 0\n")
    sched = wp / "schedule.wpi"
    sched.write_text("# Managed by AquaTrack (wake_interval_minutes=240)\nON M2 WAIT\nOFF H3 M58\n")
    monkeypatch.setenv("WITTYPI_DIR", str(wp))
    monkeypatch.setattr(capture_and_push, "wait_for_wittypi_alarm_ready", lambda **kw: None)
    monkeypatch.setattr(
        capture_and_push.subprocess,
        "run",
        lambda cmd, **kw: types.SimpleNamespace(returncode=0),
    )

    assert capture_and_push.sync_wittypi_schedule_if_changed(240, 180) is True
    updated = sched.read_text()
    assert "wake_interval_minutes=180" in updated
    assert "OFF   H2 M58" in updated
