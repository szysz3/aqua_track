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
    def __init__(self, fw_id: int = 0x37, power_mode: int = 2, alarm_regs=None, rtc_regs=None) -> None:
        self.fw_id = fw_id
        self.power_mode = power_mode
        self.alarm_regs = alarm_regs or {
            battery_telemetry.REG_CONF_SECOND_ALARM1: 0x00,
            battery_telemetry.REG_CONF_MINUTE_ALARM1: 0x00,
            battery_telemetry.REG_CONF_HOUR_ALARM1: 0x04,
            battery_telemetry.REG_CONF_DAY_ALARM1: 0x80,
        }
        self.rtc_regs = rtc_regs or {}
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
        if reg in self.rtc_regs:
            return self.rtc_regs[reg]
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


def test_self_test_fails_when_alarm1_unarmed(tmp_path: Path, monkeypatch, capsys):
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
        headers = {"Date": "Sat, 26 Dec 2099 18:00:00 GMT"}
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
    assert "WARNING: Pi clock is off by" in capsys.readouterr().out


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


def test_wittypi_rtc_os_flag_and_year_validation(monkeypatch):
    from datetime import datetime

    # Exact bytes from unsynced/reset L3V7: 0000-01-01 00:07:20 with OS flag (0x80) set
    # and ALARM1 = day 01 03:00:00 (must NOT report ALARM1_armed=True!)
    os_bus = _FakeSMBus(
        alarm_regs={
            battery_telemetry.REG_CONF_SECOND_ALARM1: 0x00,
            battery_telemetry.REG_CONF_MINUTE_ALARM1: 0x00,
            battery_telemetry.REG_CONF_HOUR_ALARM1: 0x03,
            battery_telemetry.REG_CONF_DAY_ALARM1: 0x01,
        },
        rtc_regs={
            battery_telemetry.REG_RTC_SECONDS: 0xA0,
            battery_telemetry.REG_RTC_MINUTES: 0x07,
            battery_telemetry.REG_RTC_HOURS: 0x00,
            battery_telemetry.REG_RTC_DAYS: 0x01,
            battery_telemetry.REG_RTC_MONTHS: 0x01,
            battery_telemetry.REG_RTC_YEARS: 0x00,
        },
    )
    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=lambda _: os_bus))
    status = battery_telemetry.read_wittypi_rtc_status()
    assert status is not None
    assert status.oscillator_stopped is True
    assert status.valid is False
    assert battery_telemetry.is_wittypi_startup_alarm_set(require_future=True) is False

    # OS cleared, but year still 0x00 -> still invalid/unsynced
    yr0_bus = _FakeSMBus(
        alarm_regs=os_bus.alarm_regs,
        rtc_regs={**os_bus.rtc_regs, battery_telemetry.REG_RTC_SECONDS: 0x20},
    )
    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=lambda _: yr0_bus))
    status_yr0 = battery_telemetry.read_wittypi_rtc_status()
    assert status_yr0 is not None
    assert status_yr0.oscillator_stopped is False
    assert status_yr0.valid is False
    assert battery_telemetry.is_wittypi_startup_alarm_set(require_future=True) is False

    # Synced L3V7: 2026-12-19 22:26:35, ALARM1 = 20 03:00:00 -> valid & armed
    good_bus = _FakeSMBus(
        alarm_regs={
            battery_telemetry.REG_CONF_SECOND_ALARM1: 0x00,
            battery_telemetry.REG_CONF_MINUTE_ALARM1: 0x00,
            battery_telemetry.REG_CONF_HOUR_ALARM1: 0x03,
            battery_telemetry.REG_CONF_DAY_ALARM1: 0x20,
        },
        rtc_regs={
            battery_telemetry.REG_RTC_SECONDS: 0x35,
            battery_telemetry.REG_RTC_MINUTES: 0x26,
            battery_telemetry.REG_RTC_HOURS: 0x22,
            battery_telemetry.REG_RTC_DAYS: 0x19,
            battery_telemetry.REG_RTC_MONTHS: 0x12,
            battery_telemetry.REG_RTC_YEARS: 0x26,
        },
    )
    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=lambda _: good_bus))
    status_good = battery_telemetry.read_wittypi_rtc_status()
    assert status_good is not None
    assert status_good.oscillator_stopped is False
    assert status_good.valid is True
    assert status_good.rtc_time == datetime(2026, 12, 19, 22, 26, 35)
    assert battery_telemetry.is_wittypi_startup_alarm_set(require_future=True) is True


def test_check_wittypi_init_script_and_sync_time_self_heal(tmp_path: Path, monkeypatch):
    wp = tmp_path / "wittypi"
    wp.mkdir()
    daemon = wp / "daemon.sh"
    daemon.write_text("#!/bin/sh\n")
    (wp / "schedule.wpi").write_text("# Managed by AquaTrack (wake_interval_minutes=180)\nON M2 WAIT\nOFF H2 M58\n")
    (wp / "syncTime.sh").write_text("#!/bin/sh\n")
    (wp / "runScript.sh").write_text("#!/bin/sh\n")

    broken_init = tmp_path / "wittypi_init_broken"
    broken_init.write_text("    start)\n        /tmp/wittypi/daemon.sh &\n        ;;\n")
    err = capture_and_push.check_wittypi_init_script(wp, init_path=broken_init)
    assert err is not None and "/tmp/wittypi/daemon.sh" in err

    good_init = tmp_path / "wittypi_init_good"
    good_init.write_text(f"    start)\n        {daemon} &\n        ;;\n")
    assert capture_and_push.check_wittypi_init_script(wp, init_path=good_init) is None

    # wait_for_wittypi_alarm_ready runs syncTime.sh BEFORE runScript.sh when RTC is invalid
    monkeypatch.setenv("WITTYPI_DIR", str(wp))
    bad_rtc = _FakeSMBus(
        alarm_regs={
            battery_telemetry.REG_CONF_SECOND_ALARM1: 0x00,
            battery_telemetry.REG_CONF_MINUTE_ALARM1: 0x00,
            battery_telemetry.REG_CONF_HOUR_ALARM1: 0x03,
            battery_telemetry.REG_CONF_DAY_ALARM1: 0x01,
        },
        rtc_regs={
            battery_telemetry.REG_RTC_SECONDS: 0xA0,
            battery_telemetry.REG_RTC_MINUTES: 0x03,
            battery_telemetry.REG_RTC_HOURS: 0x00,
            battery_telemetry.REG_RTC_DAYS: 0x01,
            battery_telemetry.REG_RTC_MONTHS: 0x01,
            battery_telemetry.REG_RTC_YEARS: 0x00,
        },
    )
    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=lambda _: bad_rtc))
    calls = []

    def fake_run(cmd, **kw):
        calls.append(cmd)
        if cmd[0] == "pgrep":
            return types.SimpleNamespace(returncode=1)
        return types.SimpleNamespace(returncode=0)

    monkeypatch.setattr(capture_and_push.subprocess, "run", fake_run)
    capture_and_push.wait_for_wittypi_alarm_ready(max_wait_s=0.0, self_heal=True)
    scripts = [Path(c[1]).name for c in calls if len(c) > 1 and c[0] == "/bin/bash"]
    assert scripts == ["syncTime.sh", "runScript.sh"]

    # When RTC is valid (2026) and only ALARM1 is cleared, syncTime.sh is NOT re-run
    valid_rtc_no_alarm = _FakeSMBus(
        alarm_regs={
            battery_telemetry.REG_CONF_SECOND_ALARM1: 0x00,
            battery_telemetry.REG_CONF_MINUTE_ALARM1: 0x00,
            battery_telemetry.REG_CONF_HOUR_ALARM1: 0x00,
            battery_telemetry.REG_CONF_DAY_ALARM1: 0x00,
        },
        rtc_regs={
            battery_telemetry.REG_RTC_SECONDS: 0x35,
            battery_telemetry.REG_RTC_MINUTES: 0x26,
            battery_telemetry.REG_RTC_HOURS: 0x22,
            battery_telemetry.REG_RTC_DAYS: 0x19,
            battery_telemetry.REG_RTC_MONTHS: 0x12,
            battery_telemetry.REG_RTC_YEARS: 0x26,
        },
    )
    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=lambda _: valid_rtc_no_alarm))
    calls.clear()
    capture_and_push.wait_for_wittypi_alarm_ready(max_wait_s=0.0, self_heal=True)
    scripts = [Path(c[1]).name for c in calls if len(c) > 1 and c[0] == "/bin/bash"]
    assert scripts == ["runScript.sh"]


class _StatefulBus:
    """Witty Pi register file that keeps writes; `dead` makes every access raise like a bad bus."""

    def __init__(self, rtc, alarm=None, dead: bool = False, read_only: bool = False) -> None:
        self.regs = {battery_telemetry.REG_FIRMWARE_ID: 0x37}
        self.dead = dead
        self.read_only = read_only
        if rtc is None:
            self.regs[battery_telemetry.REG_RTC_SECONDS] = 0x80  # oscillator-stop flag
        else:
            battery_telemetry._write_rtc_time(self, rtc)
        if alarm is not None:
            day, hour, minute, second = alarm
            self.regs[battery_telemetry.REG_CONF_DAY_ALARM1] = day
            self.regs[battery_telemetry.REG_CONF_HOUR_ALARM1] = hour
            self.regs[battery_telemetry.REG_CONF_MINUTE_ALARM1] = minute
            self.regs[battery_telemetry.REG_CONF_SECOND_ALARM1] = second

    @property
    def alarm(self):
        return tuple(
            self.regs.get(r, 0)
            for r in (
                battery_telemetry.REG_CONF_DAY_ALARM1,
                battery_telemetry.REG_CONF_HOUR_ALARM1,
                battery_telemetry.REG_CONF_MINUTE_ALARM1,
                battery_telemetry.REG_CONF_SECOND_ALARM1,
            )
        )

    def read_byte_data(self, addr: int, reg: int) -> int:
        if self.dead:
            raise OSError("Remote I/O error")
        return self.regs.get(reg, 0)

    def write_byte_data(self, addr: int, reg: int, val: int) -> None:
        if self.dead:
            raise OSError("Remote I/O error")
        if not (self.read_only and reg in range(27, 32)):
            self.regs[reg] = val

    def close(self) -> None:
        pass


def _shutdown_harness(tmp_path: Path, monkeypatch, bus, schedule: str, on_run_script=None):
    """Fake `~/wittypi` without syncTime.sh (as in UUGear v4.24); returns the commands executed."""
    wp = tmp_path / "wittypi"
    wp.mkdir()
    (wp / "runScript.sh").write_text("#!/bin/bash\n")
    (wp / "schedule.wpi").write_text(schedule)
    monkeypatch.setenv("WITTYPI_DIR", str(wp))
    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=lambda _: bus))
    clock = {"t": 0.0}
    monkeypatch.setattr(
        capture_and_push,
        "time",
        types.SimpleNamespace(
            monotonic=lambda: clock["t"],
            sleep=lambda s: clock.__setitem__("t", clock["t"] + s),
        ),
    )
    monkeypatch.setattr(battery_telemetry.time, "sleep", lambda _: None)
    commands = []

    def fake_run(cmd, **kw):
        if cmd[0] == "pgrep":
            return types.SimpleNamespace(returncode=1)
        commands.append(Path(cmd[1]).name)
        if cmd[1].endswith("runScript.sh") and on_run_script:
            on_run_script()
        return types.SimpleNamespace(returncode=0)

    monkeypatch.setattr(capture_and_push.subprocess, "run", fake_run)
    return commands


MANAGED_SCHEDULE = "# Managed by AquaTrack (wake_interval_minutes=240)\nON M2 WAIT\nOFF H3 M58\n"
POWER_OFF = "shutdown"


def test_shutdown_verifies_alarm_and_falls_back_to_direct_i2c(tmp_path: Path, monkeypatch):
    from datetime import datetime

    now = datetime(2026, 12, 31, 22, 30, 15)
    stale = (0x31, 0x22, 0x30, 0x00)

    # Armed already: powers off at once without touching the schedule
    bus = _StatefulBus(now, alarm=(0x01, 0x02, 0x28, 0x00))
    (tmp_path / "a").mkdir()
    ran = _shutdown_harness(tmp_path / "a", monkeypatch, bus, MANAGED_SCHEDULE)
    assert capture_and_push.safe_shutdown() is True
    assert ran == [POWER_OFF]

    # runScript.sh repairs a stale alarm: no direct write needed
    bus = _StatefulBus(now, alarm=stale)
    (tmp_path / "b").mkdir()
    ran = _shutdown_harness(
        tmp_path / "b", monkeypatch, bus, MANAGED_SCHEDULE,
        on_run_script=lambda b=bus: b.regs.update({30: 0x01, 29: 0x02, 28: 0x28, 27: 0x00}),
    )
    assert capture_and_push.safe_shutdown() is True
    assert ran == ["runScript.sh", POWER_OFF]
    assert bus.alarm == (0x01, 0x02, 0x28, 0x00)

    # runScript.sh changes nothing: ALARM1 is programmed 240 min ahead, across the year end
    bus = _StatefulBus(now, alarm=stale)
    (tmp_path / "c").mkdir()
    ran = _shutdown_harness(tmp_path / "c", monkeypatch, bus, MANAGED_SCHEDULE)
    assert capture_and_push.safe_shutdown() is True
    assert ran == ["runScript.sh", POWER_OFF]
    assert bus.alarm == (0x01, 0x02, 0x30, 0x15)

    # RTC lost its time and there is no syncTime.sh: the clock is set as well, and a custom
    # schedule file is left alone while the 180 min default wakes the Pi
    bus = _StatefulBus(None)
    (tmp_path / "d").mkdir()
    custom = "# Custom\nON M5\nOFF H11 M55\n"
    ran = _shutdown_harness(tmp_path / "d", monkeypatch, bus, custom)
    assert capture_and_push.safe_shutdown() is True
    assert ran == ["runScript.sh", POWER_OFF]
    assert battery_telemetry.read_wittypi_rtc_status().valid is True
    assert battery_telemetry.is_wittypi_startup_alarm_set(require_future=True, max_future_days=1) is True
    assert (tmp_path / "d" / "wittypi" / "schedule.wpi").read_text() == custom


def test_never_powers_off_without_a_verified_alarm(tmp_path: Path, monkeypatch):
    from datetime import datetime

    now = datetime(2026, 12, 2, 8, 0, 25)
    # I2C bus unreadable (state unknown), and registers that silently ignore writes (stale)
    cases = {
        "dead": _StatefulBus(now),
        "ignored": _StatefulBus(now, alarm=(0x02, 0x08, 0x00, 0x00), read_only=True),
    }
    cases["dead"].dead = True
    for name, bus in cases.items():
        (tmp_path / name).mkdir()
        ran = _shutdown_harness(tmp_path / name, monkeypatch, bus, MANAGED_SCHEDULE)
        assert capture_and_push.safe_shutdown() is False
        assert POWER_OFF not in ran

        # Non-zero exit is what lets the systemd fallback in ExecStopPost run
        monkeypatch.setattr(sys, "argv", ["capture_and_push.py", "--ensure-alarm"])
        try:
            capture_and_push.main()
            assert False, "expected SystemExit"
        except SystemExit as exc:
            assert exc.code == 1

    # A brief I2C glitch is retried instead of being treated as armed
    bus = _StatefulBus(now, alarm=(0x02, 0x11, 0x58, 0x00))
    (tmp_path / "glitch").mkdir()
    ran = _shutdown_harness(tmp_path / "glitch", monkeypatch, bus, MANAGED_SCHEDULE)
    bus.dead = True
    fake_time = capture_and_push.time
    monkeypatch.setattr(
        capture_and_push,
        "time",
        types.SimpleNamespace(
            monotonic=fake_time.monotonic,
            sleep=lambda s: (fake_time.sleep(s), setattr(bus, "dead", False)),
        ),
    )
    assert capture_and_push.safe_shutdown() is True
    assert ran == [POWER_OFF]


def test_boot_script_pattern_ignores_the_systemd_wrapper():
    import re

    installer = (EDGE_DIR / "scripts" / "install_service.sh").read_text()
    exec_stop = next(l for l in installer.splitlines() if l.startswith("ExecStopPost="))
    pattern = capture_and_push.WITTYPI_BOOT_SCRIPTS_PATTERN
    assert f'pgrep -f "{pattern}"' in exec_stop  # Python and shell fallback stay in step

    # `pgrep -f` sees the wrapper as `/bin/sh -c if [ ... runScript.sh ...`, without quotes
    wrapper = exec_stop.removeprefix("ExecStopPost=").replace("'", "")
    assert "runScript.sh" in wrapper
    assert not re.search(pattern, wrapper)
    assert not re.search(pattern, "/home/pi/aqua_env/bin/python capture_and_push.py --ensure-alarm")

    for cmdline in (
        "/bin/bash /home/pi/wittypi/runScript.sh 0 revise",
        "/bin/bash /home/pi/wittypi/beforeScript.sh",
        "/bin/bash /home/pi/wittypi/syncTime.sh",
        "bash ./runScript.sh",
    ):
        assert re.search(pattern, cmdline), cmdline


def _clock_harness(tmp_path: Path, monkeypatch, bus, system_now, date_header, run_script_rc: int = 0):
    """Fakes the system clock and the backend's `Date` header; returns (clock, runScript.sh runs)."""
    from datetime import datetime

    tmp_path.mkdir()
    _shutdown_harness(tmp_path, monkeypatch, bus, MANAGED_SCHEDULE)
    clock = {"t": system_now.timestamp(), "set": []}

    def clock_settime(_clock_id, value):
        clock["t"] = value
        clock["set"].append(value)

    fake_time = capture_and_push.time
    fake_time.time = lambda: clock["t"]
    fake_time.clock_settime = clock_settime
    fake_time.CLOCK_REALTIME = 0

    class _FakeDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.fromtimestamp(clock["t"], tz)

    monkeypatch.setattr(capture_and_push, "datetime", _FakeDatetime)

    class _FakeResp:
        headers = {"Date": date_header} if date_header else {}
        def __enter__(self): return self
        def __exit__(self, *a): pass

    def fake_urlopen(url, timeout=None):
        assert url == "http://10.0.0.5:8005/health"
        return _FakeResp()

    monkeypatch.setattr(capture_and_push.urllib.request, "urlopen", fake_urlopen)
    runs = []

    def fake_run(cmd, **kw):
        if cmd[0] == "pgrep":
            return types.SimpleNamespace(returncode=1)
        runs.append((Path(cmd[1]).name, battery_telemetry.read_wittypi_rtc_status().rtc_time))
        return types.SimpleNamespace(returncode=run_script_rc)

    monkeypatch.setattr(capture_and_push.subprocess, "run", fake_run)
    return clock, runs


def test_clock_is_corrected_from_backend_after_lipo_disconnect(tmp_path: Path, monkeypatch):
    from datetime import datetime, timedelta, timezone
    from email.utils import format_datetime

    sync = capture_and_push.sync_clock_from_backend
    url = "http://10.0.0.5:8005/api/meter/ingest"
    real_utc = datetime(2026, 12, 26, 18, 8, 17, tzinfo=timezone.utc)
    real = real_utc.astimezone().replace(tzinfo=None)
    header = format_datetime(real_utc, usegmt=True)
    stale = real - timedelta(days=6, hours=20, minutes=38)
    alarm = (0x20, 0x03, 0x00, 0x00)

    # daemon.sh copied the stale system time into the RTC: both are set, and only then rescheduled
    bus = _StatefulBus(stale, alarm=alarm)
    clock, runs = _clock_harness(tmp_path / "both", monkeypatch, bus, stale, header)
    assert sync(url) is True
    assert clock["set"] == [real_utc.timestamp()]
    assert runs == [("runScript.sh", real)]

    # System clock right, RTC stale: the system clock is left alone
    bus = _StatefulBus(stale, alarm=alarm)
    clock, runs = _clock_harness(tmp_path / "rtc", monkeypatch, bus, real, header)
    assert sync(url) is True
    assert clock["set"] == []
    assert runs == [("runScript.sh", real)]

    # runScript.sh fails: the wakeup is programmed directly, 240 min after the corrected time
    bus = _StatefulBus(stale, alarm=alarm)
    _clock_harness(tmp_path / "failed", monkeypatch, bus, stale, header, run_script_rc=1)
    assert sync(url) is True
    wake = real + timedelta(minutes=240)
    to_bcd = battery_telemetry._int_to_bcd
    assert bus.alarm == tuple(map(to_bcd, (wake.day, wake.hour, wake.minute, wake.second)))


def test_clock_is_left_alone_when_right_or_unverifiable(tmp_path: Path, monkeypatch):
    from datetime import datetime, timedelta, timezone
    from email.utils import format_datetime

    real_utc = datetime(2026, 12, 26, 18, 8, 17, tzinfo=timezone.utc)
    real = real_utc.astimezone().replace(tzinfo=None)
    header = format_datetime(real_utc, usegmt=True)
    stale = real - timedelta(days=6)
    cases = {
        "small_drift": (real - timedelta(seconds=20), header),
        "no_header": (stale, None),
        "garbage": (stale, "not a date"),
        "backend_clock_unset": (stale, "Thu, 01 Jan 1970 00:00:10 GMT"),
    }
    for name, (now, date_header) in cases.items():
        bus = _StatefulBus(now, alarm=(0x20, 0x03, 0x00, 0x00))
        before = dict(bus.regs)
        clock, runs = _clock_harness(tmp_path / name, monkeypatch, bus, now, date_header)
        assert capture_and_push.sync_clock_from_backend("http://10.0.0.5:8005/api/meter/ingest") is False
        assert (clock["set"], runs, bus.regs) == ([], [], before), name

    # A failure (backend gone, not root) must never abort the capture run
    def refuse(*a, **kw):
        raise PermissionError("Operation not permitted")

    monkeypatch.setattr(capture_and_push.urllib.request, "urlopen", refuse)
    assert capture_and_push.sync_clock_from_backend("http://10.0.0.5:8005/api/meter/ingest") is False


def test_setup_keeps_synced_settings_in_root_owned_edge_config(tmp_path: Path):
    import json
    import os
    import re
    import subprocess

    script = (EDGE_DIR / "scripts" / "setup_rpi.sh").read_text()
    func = re.search(r"^persist_edge_backend_url\(\) \{.*?^PYEOF\n\}", script, re.S | re.M).group(0)
    # The Pi user cannot read the root:root 0600 file, so going through run_user is the bug
    stubs = f'EDGE_DIR="{tmp_path}"\nrun_root() {{ "$@"; }}\nrun_user() {{ exit 97; }}\n'

    def persist():
        return subprocess.run(
            ["bash", "-c", f"set -e\n{stubs}{func}\npersist_edge_backend_url http://new"],
            capture_output=True,
        ).returncode

    cfg = tmp_path / "edge_config.json"
    synced = {"backend_url": "http://old", "active_led_indices": [3, 4, 5, 6, 11], "led_brightness": 0.3}
    cfg.write_text(json.dumps(synced))
    assert persist() == 0
    assert json.loads(cfg.read_text()) == {**synced, "backend_url": "http://new"}

    cfg.write_text("{broken")
    assert persist() == 0
    assert json.loads(cfg.read_text()) == {"backend_url": "http://new"}

    if os.geteuid() != 0:  # root ignores file modes
        cfg.write_text(json.dumps(synced))
        cfg.chmod(0o000)
        assert persist() != 0  # abort rather than overwrite settings that could not be read
        cfg.chmod(0o600)
        assert json.loads(cfg.read_text()) == synced
