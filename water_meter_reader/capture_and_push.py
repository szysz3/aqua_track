#!/usr/bin/env python3
"""
One-Shot Battery Capture & Push Client for Raspberry Pi Zero 2 W +
Raspberry Pi HQ Camera + 16-LED NeoPixel Ring + Witty Pi 4 L3V7.

Key reliability & dark-garage accuracy guarantees:
1. Hard OS-level watchdog (`SIGALRM`, default 85s): guarantees the process can
   never hang on camera/network I/O and drain the 10,000 mAh LiPo battery.
2. Witty Pi 4 L3V7 safe synchronization: waits briefly if Witty Pi's daemon.sh
   is still scheduling the next RTC alarm so we never shut down before ALARM1 is set.
3. Dark-garage adaptive exposure & brightness verification:
   - Illuminates the asymmetric 6-LED anti-glare NeoPixel subset BEFORE starting
     the HQ Camera ISP so Auto-Exposure & AWB converge cleanly in a 0-lux garage.
   - Uses highlight-protected AE (`ExposureValue = -0.4`) and checks the captured
     JPEG's luminance in memory: if severely overexposed or underexposed, takes
     one immediate corrective bracketed shot while the camera is still open.
4. Network resilience: retries HTTP POST on transient Wi-Fi glitches.
5. Clean `sudo shutdown -h now` so Witty Pi 4 L3V7 detects TXD going LOW and
   cuts the 5V boost converter completely.
"""

import argparse
import io
import json
import logging
import os
import re
import shutil
import signal
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from battery_telemetry import (
    MIN_VALID_RTC_YEAR,
    arm_wittypi_startup_alarm,
    configure_wittypi_low_power,
    is_wittypi_startup_alarm_set,
    read_battery_status,
    read_wittypi_rtc_status,
    set_wittypi_rtc,
)
from led import DEFAULT_ACTIVE_INDICES, DEFAULT_WARM_WHITE, NeoPixelController

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("aquatrack.oneshot")

CONFIG_PATH = Path(__file__).parent / "edge_config.json"
MAINTENANCE_FLAGS = [
    Path("/boot/firmware/aquatrack_maintenance"),
    Path("/boot/aquatrack_maintenance"),
    Path("/tmp/aquatrack_maintenance"),
]
MAX_RUNTIME_SECONDS = 85
NON_RETRYABLE_HTTP_CODES = {400, 401, 403, 404, 413, 422}
# Small enough that correcting ordinary RTC drift still falls inside the schedule's 2 min ON
# window: rescheduling after that window skips the next wakeup.
MAX_CLOCK_DRIFT_S = 30.0


class WatchdogTimeoutError(BaseException):
    """Raised from SIGALRM as a BaseException so no `except Exception`/`OSError` can swallow it."""


def load_edge_config(
    backend_url_override: Optional[str] = None,
    api_key_override: Optional[str] = None,
) -> Dict[str, Any]:
    env_url = os.getenv("AQUATRACK_BACKEND_URL")
    env_api_key = os.getenv("AQUATRACK_API_KEY")
    defaults: Dict[str, Any] = {
        "backend_url": env_url or "http://192.168.1.50:8080/api/meter/ingest",
        "api_key": env_api_key or "",
        "active_led_indices": list(DEFAULT_ACTIVE_INDICES),
        "led_brightness": 0.22,
        "led_color_rgb": list(DEFAULT_WARM_WHITE),
        "still_width": 2028,
        "still_height": 1520,
        "exposure_mode": "auto",  # "auto" (recommended in dark garage) or "manual"
        "exposure_ev": -0.4,      # Slight negative EV prevents white dial specular clipping
        "exposure_us": 20000,     # Used only when exposure_mode == "manual"
        "analogue_gain": 2.0,     # Used only when exposure_mode == "manual"
        "awb_mode": "indoor",     # Stabilizes IMX477 AWB under warm WS2812B LEDs ("auto", "indoor", "incandescent", "tungsten", "fluorescent")
        "colour_gains": None,     # Optional fixed [r_gain, b_gain] tuple (disables AWB when set)
        "wake_interval_minutes": 180,
    }
    if CONFIG_PATH.exists():
        try:
            defaults.update(json.loads(CONFIG_PATH.read_text()))
        except Exception as exc:
            logger.warning("Failed to read %s: %s", CONFIG_PATH, exc)
    # Explicit systemd/shell env overrides stale edge_config.json, and CLI overrides env
    if env_url:
        defaults["backend_url"] = env_url
    if env_api_key:
        defaults["api_key"] = env_api_key
    if backend_url_override:
        defaults["backend_url"] = backend_url_override
    if api_key_override is not None:
        defaults["api_key"] = api_key_override
    return defaults


def save_edge_config(cfg: Dict[str, Any], persist_api_key: bool = False) -> None:
    """
    Atomically persists edge configuration to `edge_config.json`.
    Never writes an environment-supplied `AQUATRACK_API_KEY` to disk; when an explicit
    CLI `--api-key` is persisted, restricts file permissions to `0600`.
    """
    to_save = dict(cfg)
    if not persist_api_key:
        to_save.pop("api_key", None)

    try:
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(CONFIG_PATH.parent),
            prefix=".edge_config.",
            suffix=".tmp",
        )
        try:
            if persist_api_key and to_save.get("api_key"):
                os.chmod(tmp_name, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(to_save, handle, indent=2)
                handle.flush()
            os.replace(tmp_name, CONFIG_PATH)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
    except Exception as exc:
        logger.warning("Could not persist edge_config.json: %s", exc)


def _measure_center_brightness(jpeg_bytes: bytes) -> Optional[Tuple[float, float]]:
    """
    Returns (mean_luma, p95_luma) on the central 60% dial region of the JPEG
    to verify exposure in a dark garage. Returns None if Pillow is unavailable.
    """
    try:
        from PIL import Image  # type: ignore

        img = Image.open(io.BytesIO(jpeg_bytes)).convert("L")
        w, h = img.size
        crop = img.crop((int(w * 0.2), int(h * 0.2), int(w * 0.8), int(h * 0.8)))
        small = crop.resize((128, 128))
        hist = small.histogram()
        total = sum(hist)
        if total == 0:
            return None
        mean_luma = sum(i * count for i, count in enumerate(hist)) / float(total)
        cum = 0
        p95_luma = 255.0
        for i, count in enumerate(hist):
            cum += count
            if cum >= total * 0.95:
                p95_luma = float(i)
                break
        return (mean_luma, p95_luma)
    except Exception:
        return None


def resolve_wittypi_dir() -> Optional[Path]:
    """
    Locates the UUGear Witty Pi 4 installation directory regardless of Pi username
    (works for `pi` or any custom username, including under sudo/systemd).
    """
    env_dir = os.getenv("WITTYPI_DIR")
    if env_dir:
        candidate = Path(env_dir)
        if candidate.is_dir():
            return candidate

    candidates = []
    sudo_user = os.getenv("SUDO_USER")
    if sudo_user:
        candidates.append(Path("/home") / sudo_user / "wittypi")
    candidates.append(Path.home() / "wittypi")
    # Check sibling of repo root (e.g. /home/<user>/aqua_track -> /home/<user>/wittypi)
    repo_parent = Path(__file__).resolve().parent.parent.parent
    candidates.append(repo_parent / "wittypi")
    candidates.append(Path("/home/pi/wittypi"))

    for path in candidates:
        if path.is_dir():
            return path

    home_root = Path("/home")
    if home_root.is_dir():
        for entry in sorted(home_root.iterdir()):
            cand = entry / "wittypi"
            if cand.is_dir():
                return cand
    return None


def capture_still_jpeg(cfg: Dict[str, Any], leds: NeoPixelController) -> bytes:
    """
    Illuminates anti-glare NeoPixels, allows ISP AE/AWB to lock on the Sensus 820
    dial face in pitch darkness, verifies luminance, and shuts LEDs off immediately.
    """
    if not leds.available:
        logger.warning(
            "NeoPixel ring is NOT available (%s) — photo may be underexposed in a dark garage!",
            leds.init_error or "unknown error",
        )
    leds.illuminate(
        active_indices=cfg.get("active_led_indices"),
        color=tuple(cfg.get("led_color_rgb", DEFAULT_WARM_WHITE)),
        brightness=cfg.get("led_brightness", 0.22),
    )
    try:
        # Let WS2812B output stabilize BEFORE camera sensor opens
        time.sleep(0.12)
        use_manual = str(cfg.get("exposure_mode", "auto")).lower() == "manual"
        base_ev = float(cfg.get("exposure_ev", -0.4))
        width = int(cfg.get("still_width", 2028))
        height = int(cfg.get("still_height", 1520))

        try:
            from picamera2 import Picamera2  # type: ignore

            cam = Picamera2()
            try:
                still_cfg = cam.create_still_configuration(
                    main={"size": (width, height)}
                )
                cam.configure(still_cfg)
                cam.start()

                if use_manual:
                    cam.set_controls(
                        {
                            "AeEnable": False,
                            "ExposureTime": int(cfg.get("exposure_us", 20000)),
                            "AnalogueGain": float(cfg.get("analogue_gain", 2.0)),
                        }
                    )
                else:
                    # Centre-weighted AE (`AeMeteringMode=0`) + highlight-protecting negative EV
                    cam.set_controls(
                        {
                            "AeEnable": True,
                            "AwbEnable": True,
                            "AeMeteringMode": 0,
                            "ExposureValue": base_ev,
                        }
                    )

                # Stabilize IMX477 white balance under narrow-band warm WS2812B LEDs
                colour_gains = cfg.get("colour_gains")
                awb_mode_name = str(cfg.get("awb_mode", "indoor")).strip().lower()
                if (
                    isinstance(colour_gains, (list, tuple))
                    and len(colour_gains) == 2
                ):
                    try:
                        cam.set_controls(
                            {
                                "AwbEnable": False,
                                "ColourGains": (float(colour_gains[0]), float(colour_gains[1])),
                            }
                        )
                    except Exception as exc:
                        logger.debug("Ignoring unsupported ColourGains control: %s", exc)
                elif awb_mode_name and awb_mode_name != "auto":
                    awb_mode_map = {
                        "incandescent": 1,
                        "tungsten": 2,
                        "fluorescent": 3,
                        "indoor": 4,
                        "daylight": 5,
                        "cloudy": 6,
                    }
                    if awb_mode_name in awb_mode_map:
                        try:
                            cam.set_controls({"AwbMode": awb_mode_map[awb_mode_name]})
                        except Exception as exc:
                            logger.debug("Ignoring unsupported AwbMode=%s: %s", awb_mode_name, exc)

                # ~0.65s (~20 ISP frames) ensures deterministic AE & AWB lock in 0-lux garage
                time.sleep(0.35 if use_manual else 0.65)

                buf = io.BytesIO()
                cam.capture_file(buf, format="jpeg")
                jpeg_bytes = buf.getvalue()

                # In-memory brightness sanity check: auto-bracket once if severely clipped or dark
                stats = _measure_center_brightness(jpeg_bytes)
                if stats is not None and not use_manual:
                    mean_luma, p95_luma = stats
                    logger.info(
                        "Dial luminance check: mean=%.1f, p95=%.1f", mean_luma, p95_luma
                    )
                    corrective_ev: Optional[float] = None
                    if mean_luma > 205.0 or (p95_luma >= 252.0 and mean_luma > 175.0):
                        corrective_ev = max(-2.5, base_ev - 1.0)
                    elif mean_luma < 45.0:
                        corrective_ev = min(2.0, base_ev + 1.0)

                    if corrective_ev is not None:
                        logger.warning(
                            "Re-capturing with corrective EV=%.1f (mean=%.1f)",
                            corrective_ev,
                            mean_luma,
                        )
                        cam.set_controls({"ExposureValue": corrective_ev})
                        time.sleep(0.45)
                        buf2 = io.BytesIO()
                        cam.capture_file(buf2, format="jpeg")
                        jpeg_bytes = buf2.getvalue()

                return jpeg_bytes
            finally:
                try:
                    cam.stop()
                except Exception:
                    pass
                try:
                    cam.close()
                except Exception:
                    pass

        except ImportError:
            # CLI fallback using rpicam-jpeg (Bookworm+) or libcamera-jpeg (Bullseye)
            binary = (
                shutil.which("rpicam-jpeg")
                or shutil.which("libcamera-jpeg")
                or "rpicam-jpeg"
            )
            cmd = [
                binary,
                "-n",
                "-t",
                "650",
                "--metering",
                "centre",
                "--width",
                str(width),
                "--height",
                str(height),
                "-o",
                "-",
            ]
            if use_manual:
                cmd.extend(
                    [
                        "--shutter",
                        str(cfg.get("exposure_us", 20000)),
                        "--gain",
                        str(cfg.get("analogue_gain", 2.0)),
                    ]
                )
            else:
                cmd.extend(["--ev", str(base_ev)])
            awb_mode_name = str(cfg.get("awb_mode", "indoor")).strip().lower()
            valid_cli_awb = {
                "auto",
                "incandescent",
                "tungsten",
                "fluorescent",
                "indoor",
                "daylight",
                "cloudy",
            }
            if awb_mode_name in valid_cli_awb:
                cmd.extend(["--awb", awb_mode_name])
            res = subprocess.run(cmd, capture_output=True, check=True, timeout=12)
            return res.stdout
    finally:
        leds.off()


def wait_for_network_ready(url: str, max_wait_s: float = 15.0) -> bool:
    """
    Waits briefly on cold boot until the backend host:port is TCP-reachable so slow
    Wi-Fi DHCP association on Raspberry Pi Zero 2 W does not burn the HTTP retry budget.
    """
    parsed = urllib.parse.urlsplit(url)
    host = parsed.hostname
    if not host:
        return True
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    deadline = time.monotonic() + max(0.0, float(max_wait_s))
    attempt = 0
    while True:
        attempt += 1
        try:
            with socket.create_connection((host, port), timeout=1.5):
                return True
        except OSError as exc:
            if time.monotonic() >= deadline:
                logger.warning(
                    "Backend %s:%d not reachable after %.1fs (%s); attempting POST anyway.",
                    host,
                    port,
                    max_wait_s,
                    exc,
                )
                return False
            if attempt == 1:
                logger.info("Waiting for Wi-Fi / LAN route to %s:%d...", host, port)
            time.sleep(1.0)


def post_multipart_ingest(
    url: str,
    jpeg_bytes: bytes,
    battery_voltage: Any,
    battery_percent: Any,
    power_mode: str = "unknown",
    temperature_c: Any = None,
    skip_ocr: bool = False,
    api_key: Optional[str] = None,
    timeout: float = 50.0,
    retries: int = 1,
    capture_id: Optional[str] = None,
) -> Dict[str, Any]:
    boundary = f"----AquaTrackBoundary{uuid.uuid4().hex}"
    body = io.BytesIO()

    def write_field(name: str, value: str) -> None:
        body.write(f"--{boundary}\r\n".encode())
        body.write(
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        )

    if battery_voltage is not None:
        write_field("battery_voltage", str(battery_voltage))
    if battery_percent is not None:
        write_field("battery_percent", str(battery_percent))
    if power_mode:
        write_field("power_mode", power_mode)
    if temperature_c is not None:
        write_field("temperature_c", str(temperature_c))
    if skip_ocr:
        write_field("skip_ocr", "true")

    body.write(f"--{boundary}\r\n".encode())
    body.write(
        b'Content-Disposition: form-data; name="image"; filename="meter.jpg"\r\n'
        b"Content-Type: image/jpeg\r\n\r\n"
    )
    body.write(jpeg_bytes)
    body.write(f"\r\n--{boundary}--\r\n".encode())
    payload = body.getvalue()

    req_capture_id = capture_id or uuid.uuid4().hex
    headers: Dict[str, str] = {
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "X-Capture-Id": req_capture_id,
    }
    if api_key:
        headers["X-API-Key"] = api_key

    last_err: Optional[Exception] = None
    for attempt in range(1, retries + 2):
        try:
            req = urllib.request.Request(
                url,
                data=payload,
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")
            last_err = RuntimeError(f"HTTP {exc.code}: {err_body}")
            if exc.code in NON_RETRYABLE_HTTP_CODES or attempt > retries:
                raise last_err from exc
            delay = 2.5 * attempt
            logger.warning(
                "POST attempt %d/%d failed (%s); retrying in %.1fs...",
                attempt,
                retries + 1,
                last_err,
                delay,
            )
            time.sleep(delay)
        except Exception as exc:
            last_err = exc
            if attempt <= retries:
                delay = 2.5 * attempt
                logger.warning(
                    "POST attempt %d/%d failed (%s); retrying in %.1fs...",
                    attempt,
                    retries + 1,
                    exc,
                    delay,
                )
                time.sleep(delay)
    raise RuntimeError(f"All POST attempts failed: {last_err}")


def is_maintenance_mode(no_shutdown_flag: bool) -> bool:
    if no_shutdown_flag or os.getenv("AQUATRACK_MAINTENANCE") == "1":
        return True
    return any(p.exists() for p in MAINTENANCE_FLAGS)


# Anchored to "<shell> <path>/<script>.sh": an unanchored name also matches the systemd
# `sh -c '... runScript.sh ...'` wrapper that starts us, which cost a full timeout on every wake.
WITTYPI_BOOT_SCRIPTS_PATTERN = r"^[^ ]*sh [^ ]*(syncTime|beforeScript|runScript)[.]sh"
FALLBACK_WAKE_INTERVAL_MINUTES = 180
MANAGED_WAKE_INTERVAL_RE = re.compile(r"wake_interval_minutes\s*=\s*(\d+)")


def _read_managed_schedule_interval(sched_path: Path) -> Optional[int]:
    """Reads `wake_interval_minutes=<N>` from an AquaTrack-managed `schedule.wpi`, if present."""
    if not sched_path.exists():
        return None
    text = sched_path.read_text(errors="ignore")
    if "Managed by AquaTrack" not in text and "AquaTrack" not in text:
        return None
    match = MANAGED_WAKE_INTERVAL_RE.search(text)
    return int(match.group(1)) if match else None


def _alarm_max_future_days(wittypi_dir: Optional[Path]) -> Optional[float]:
    if wittypi_dir is None:
        return 7.0
    sched_path = wittypi_dir / "schedule.wpi"
    if not sched_path.exists():
        return 7.0
    text = sched_path.read_text(errors="ignore")
    if "Managed by AquaTrack" not in text and "AquaTrack" not in text:
        return None  # Respect custom schedules (e.g. weekly/monthly)
    sched_min = _read_managed_schedule_interval(sched_path)
    if sched_min is None:
        return 7.0
    return max(2.0, (sched_min / 1440.0) * 2.5)


def _wittypi_boot_script_running() -> bool:
    try:
        res = subprocess.run(
            ["pgrep", "-f", WITTYPI_BOOT_SCRIPTS_PATTERN],
            capture_output=True,
            timeout=2,
        )
        return res.returncode == 0
    except Exception:
        return False


def wait_for_wittypi_alarm_ready(
    max_wait_s: float = 12.0, self_heal: bool = True
) -> bool:
    """
    Waits for Witty Pi 4 L3V7's boot scripts (`syncTime.sh`, `beforeScript.sh`, `runScript.sh`)
    to finish, then verifies over I2C that the hardware startup alarm (ALARM1) is armed in the
    FUTURE. An unreadable alarm (I2C error) counts as unverified and is retried, not as armed.

    If ALARM1 stays unset, stale or unreadable, self-heals in order: `syncTime.sh` (RTC invalid),
    `runScript.sh`, then programming ALARM1 directly over I2C.

    Returns True when it is safe to power off (alarm verified, or no Witty Pi software installed)
    and False when no future wakeup could be verified. With `self_heal=False` it only waits for
    the boot scripts and returns whether they finished.
    """
    wittypi_dir = resolve_wittypi_dir()
    if wittypi_dir is None:
        return True

    max_days = _alarm_max_future_days(wittypi_dir)

    def alarm_armed() -> bool:
        return (
            is_wittypi_startup_alarm_set(require_future=True, max_future_days=max_days) is True
        )

    deadline = time.monotonic() + max_wait_s
    while time.monotonic() < deadline:
        script_running = _wittypi_boot_script_running()
        armed = alarm_armed() if self_heal else True
        if not script_running and armed:
            return True

        logger.info(
            "Waiting for Witty Pi ALARM1 (boot_script=%s, alarm_future=%s)...",
            script_running,
            armed if self_heal else "not checked",
        )
        time.sleep(0.8)

    if not self_heal:
        return False
    if alarm_armed():
        return True

    # Sync the RTC first when it lost time (e.g. after pulling the LiPo) and system time is valid,
    # then let UUGear's own scheduler recompute the next wakeup from schedule.wpi.
    run_script = wittypi_dir / "runScript.sh"
    sync_script = wittypi_dir / "syncTime.sh"
    sched_path = wittypi_dir / "schedule.wpi"
    if run_script.exists() and sched_path.exists():
        rtc_status = read_wittypi_rtc_status()
        if (
            rtc_status is not None
            and not rtc_status.valid
            and sync_script.exists()
            and datetime.now().year >= 2024
        ):
            logger.warning(
                "Witty Pi RTC is invalid (%s)! Self-healing via %s...",
                rtc_status.reason,
                sync_script,
            )
            try:
                subprocess.run(
                    ["/bin/bash", str(sync_script)],
                    cwd=str(wittypi_dir),
                    timeout=10,
                    check=False,
                )
            except Exception as exc:
                logger.error("Self-healing syncTime.sh failed: %s", exc)
        logger.warning(
            "Witty Pi ALARM1 was unset/stale before shutdown! Self-healing via %s...",
            run_script,
        )
        try:
            subprocess.run(
                ["/bin/bash", str(run_script)], cwd=str(wittypi_dir), timeout=12, check=False
            )
        except Exception as exc:
            logger.error("Self-healing runScript.sh failed: %s", exc)
        if alarm_armed():
            return True

    wake_min = _read_managed_schedule_interval(sched_path) or FALLBACK_WAKE_INTERVAL_MINUTES
    logger.error(
        "ALARM1 is still not armed; programming a wakeup in %d min directly over I2C", wake_min
    )
    return arm_wittypi_startup_alarm(wake_min) and alarm_armed()


def check_wittypi_init_script(
    wittypi_dir: Optional[Path],
    init_path: Path = Path("/etc/init.d/wittypi"),
) -> Optional[str]:
    """
    Validates `/etc/init.d/wittypi` does not reference a broken or `/tmp/wittypi`
    daemon path. Returns an error message when broken, or `None` when healthy or absent.
    """
    if not init_path.is_file():
        return None
    try:
        content = init_path.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:
        return f"Could not read {init_path}: {exc}"
    match = re.search(r"^\s*(\S+/daemon\.sh)(?:\s|$)", content, re.MULTILINE)
    if not match:
        return f"{init_path} does not invoke daemon.sh"
    daemon_path = Path(match.group(1))
    expected_daemon = wittypi_dir / "daemon.sh" if wittypi_dir else None
    is_expected = expected_daemon is not None and daemon_path == expected_daemon
    if not daemon_path.exists() or (str(daemon_path).startswith("/tmp/") and not is_expected):
        expected = str(expected_daemon) if expected_daemon else "<wittypi_dir>/daemon.sh"
        return (
            f"{init_path} points to broken path '{daemon_path}' (expected '{expected}')"
        )
    return None


def sync_wittypi_schedule_if_changed(old_wake_min: Any, new_wake_min: Any) -> bool:
    """
    If `wake_interval_minutes` was updated remotely via the Docker backend `/setup` UI,
    regenerates the detected `wittypi/schedule.wpi` (if managed by AquaTrack) and runs
    `runScript.sh` so Witty Pi 4 L3V7's RTC immediately adopts the new wake cadence.

    Compares directly against the interval recorded in `schedule.wpi` (source of truth)
    so interrupted runs or `--preview-loop` config saves can never cause permanent desync.
    Returns True if `schedule.wpi` is up to date (or custom/not applicable), False on write/exec error.
    """
    try:
        new_min = int(new_wake_min)
        if new_min < 5:
            return True
    except (TypeError, ValueError):
        return True

    wittypi_dir = resolve_wittypi_dir()
    if wittypi_dir is None:
        return True
    sched_path = wittypi_dir / "schedule.wpi"
    run_script = wittypi_dir / "runScript.sh"
    if not run_script.exists():
        return True

    # Respect user-authored custom multi-slot schedules (only overwrite if managed by AquaTrack or absent)
    current_sched_min: Optional[int] = None
    if sched_path.exists():
        existing = sched_path.read_text(errors="ignore")
        if "Managed by AquaTrack" not in existing and "AquaTrack" not in existing:
            logger.info("Custom schedule.wpi detected; skipping automatic wake_interval overwrite.")
            return True
        current_sched_min = _read_managed_schedule_interval(sched_path)

    effective_old = current_sched_min if current_sched_min is not None else old_wake_min
    try:
        if effective_old is not None and new_min == int(effective_old):
            return True
    except (TypeError, ValueError):
        pass

    on_min = 2 if new_min >= 6 else 1
    off_total = max(1, new_min - on_min)
    off_h, off_m = divmod(off_total, 60)
    if off_h > 0 and off_m > 0:
        off_str = f"H{off_h} M{off_m}"
    elif off_h > 0:
        off_str = f"H{off_h}"
    else:
        off_str = f"M{off_m}"

    content = (
        f"# Managed by AquaTrack (wake_interval_minutes={new_min})\n"
        "BEGIN 2026-01-01 00:00:00\n"
        "END   2035-12-31 23:59:59\n"
        f"ON    M{on_min} WAIT\n"
        f"OFF   {off_str}\n"
    )
    try:
        wait_for_wittypi_alarm_ready(max_wait_s=5.0, self_heal=False)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(wittypi_dir),
            prefix=".schedule.",
            suffix=".tmp",
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(content)
                handle.flush()
            os.chmod(tmp_name, 0o644)
            os.replace(tmp_name, sched_path)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
        res = subprocess.run(
            ["/bin/bash", str(run_script)], cwd=str(wittypi_dir), timeout=12, check=False
        )
        rc = getattr(res, "returncode", 0)
        if rc != 0:
            logger.warning("runScript.sh exited with code %s while updating schedule.wpi", rc)
            return False
        logger.info("Updated Witty Pi schedule.wpi to %d-minute cycle (OFF %s)", new_min, off_str)
        return True
    except Exception as exc:
        logger.warning("Could not apply updated Witty Pi schedule.wpi: %s", exc)
        return False


def _parse_http_date(value: Optional[str]) -> Optional[datetime]:
    """Parses an HTTP `Date` header into an aware UTC datetime; None if missing or implausible."""
    try:
        parsed = parsedate_to_datetime(value or "")
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed if parsed.year >= 2000 + MIN_VALID_RTC_YEAR else None


def _backend_health_url(backend_url: str) -> str:
    parsed = urllib.parse.urlsplit(backend_url)
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "/health", "", ""))


def sync_clock_from_backend(backend_url: str) -> bool:
    """
    Corrects the system clock and Witty Pi RTC from the backend's HTTP `Date` header, then
    reschedules the next wakeup. Returns True when a correction was made.

    UUGear's daemon.sh turns NTP off on every boot with a plausible RTC. After the LiPo is
    unplugged (the L3V7 has no backup cell) it copies the stale system time into the RTC, so
    without this nothing would ever correct the clock again.
    """
    try:
        with urllib.request.urlopen(_backend_health_url(backend_url), timeout=3.0) as resp:
            backend_time = _parse_http_date(resp.headers.get("Date"))
        if backend_time is None:
            return False

        rtc = read_wittypi_rtc_status()
        system_drift = time.time() - backend_time.timestamp()
        backend_local = backend_time.astimezone().replace(tzinfo=None)
        rtc_ok = rtc is None or (
            rtc.valid
            and rtc.rtc_time is not None
            and abs((rtc.rtc_time - backend_local).total_seconds()) <= MAX_CLOCK_DRIFT_S
        )
        system_ok = abs(system_drift) <= MAX_CLOCK_DRIFT_S
        if system_ok and rtc_ok:
            return False

        logger.warning(
            "Clock is wrong (system off by %.0fs, RTC=%s); setting it to backend time %s",
            system_drift,
            rtc.rtc_time if rtc is not None else "n/a",
            backend_local,
        )
        if not system_ok:
            time.clock_settime(time.CLOCK_REALTIME, backend_time.timestamp())
        if rtc is None:
            return True

        # ALARM1 was computed from the old time: let the boot scripts finish, then redo it
        wait_for_wittypi_alarm_ready(max_wait_s=5.0, self_heal=False)
        if not set_wittypi_rtc(datetime.now()):
            logger.error("Could not set the Witty Pi RTC")
        wittypi_dir = resolve_wittypi_dir()
        if wittypi_dir is None:
            return True
        run_script = wittypi_dir / "runScript.sh"
        sched_path = wittypi_dir / "schedule.wpi"
        rescheduled = False
        if run_script.exists() and sched_path.exists():
            try:
                res = subprocess.run(
                    ["/bin/bash", str(run_script)], cwd=str(wittypi_dir), timeout=12, check=False
                )
                rescheduled = res.returncode == 0
            except Exception as exc:
                logger.error("runScript.sh failed after the clock change: %s", exc)
        if not rescheduled:
            arm_wittypi_startup_alarm(
                _read_managed_schedule_interval(sched_path) or FALLBACK_WAKE_INTERVAL_MINUTES
            )
        return True
    except Exception as exc:
        logger.warning("Could not sync the clock from the backend: %s", exc)
        return False


def safe_shutdown() -> bool:
    """
    Powers off only once a future wakeup is verified. Otherwise returns False and leaves the
    power on, so systemd's `ExecStopPost` gets a second attempt before its battery safeguard.
    """
    if not wait_for_wittypi_alarm_ready():
        logger.critical("No verified Witty Pi wakeup; NOT shutting down from this process")
        return False
    logger.info("Initiating clean shutdown (Witty Pi 4 L3V7 will cut 5V when TXD goes LOW)...")
    subprocess.run(["sudo", "shutdown", "-h", "now"], check=False)
    return True


def run_preview_loop(
    cfg: Dict[str, Any],
    leds: NeoPixelController,
    backend_url_override: Optional[str] = None,
    api_key_override: Optional[str] = None,
) -> None:
    """
    Interactive lens-focusing mode (`--preview-loop`): captures and uploads a preview
    photo (`skip_ocr=true`) every 3 seconds so you can focus the Arducam M12 lens live
    in http://<DOCKER_HOST_IP>:8080/setup without running a web server on the Pi.
    """
    parsed = urllib.parse.urlsplit(cfg["backend_url"])
    setup_url = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "/setup", "", ""))
    logger.info("Starting focus preview loop -> open %s in a browser (Ctrl+C to stop)", setup_url)
    try:
        while True:
            try:
                cfg = load_edge_config(
                    backend_url_override=backend_url_override,
                    api_key_override=api_key_override,
                )
                jpeg_data = capture_still_jpeg(cfg, leds)
                resp = post_multipart_ingest(
                    url=cfg["backend_url"],
                    jpeg_bytes=jpeg_data,
                    battery_voltage=None,
                    battery_percent=None,
                    skip_ocr=True,
                    api_key=cfg.get("api_key") or None,
                    timeout=15.0,
                    retries=0,
                )
                remote_cfg = resp.get("edge_config")
                if isinstance(remote_cfg, dict):
                    old_wake = cfg.get("wake_interval_minutes")
                    before = {k: cfg.get(k) for k in remote_cfg}
                    cfg.update(remote_cfg)
                    if not sync_wittypi_schedule_if_changed(
                        old_wake, remote_cfg.get("wake_interval_minutes")
                    ):
                        cfg["wake_interval_minutes"] = old_wake
                    after = {k: cfg.get(k) for k in remote_cfg}
                    if after != before:
                        save_edge_config(cfg, persist_api_key=api_key_override is not None)
                logger.info("Uploaded focus preview frame (%d bytes)", len(jpeg_data))
            except KeyboardInterrupt:
                raise
            except Exception as exc:
                logger.warning("Preview frame failed (%s); retrying in 3s...", exc)
            time.sleep(3.0)
    except KeyboardInterrupt:
        logger.info("Preview loop stopped.")
    finally:
        leds.off()


def run_self_test(
    cfg: Dict[str, Any],
    leds: NeoPixelController,
    allow_no_wittypi: bool = False,
) -> int:
    """
    Non-destructive hardware & network pre-flight check (`--self-test`) to run after
    assembling the case and before enabling autonomous battery mode.
    """
    ok = True
    print("=== AquaTrack Edge Self-Test ===")
    print(f"Backend URL      : {cfg['backend_url']}")
    wittypi_dir = resolve_wittypi_dir()
    print(f"Witty Pi dir     : {wittypi_dir or 'NOT FOUND'}")
    if wittypi_dir is None and not allow_no_wittypi:
        ok = False
        print("  FAIL: Witty Pi software directory not found (install WittyPi4 or pass --allow-no-wittypi)")

    battery = read_battery_status()
    rtc_status = read_wittypi_rtc_status()
    fw_str = f"0x{battery.firmware_id:02X}" if battery.firmware_id is not None else "n/a"
    alarm_armed = is_wittypi_startup_alarm_set(
        require_future=True, max_future_days=_alarm_max_future_days(wittypi_dir)
    )
    print(
        f"Witty Pi I2C     : source={battery.source}, fw={fw_str}, "
        f"V={battery.voltage}V, pct={battery.percent}%, mode={battery.power_mode}, "
        f"temp={battery.temperature_c}C, ALARM1_armed={alarm_armed}"
    )
    if rtc_status is not None:
        rtc_str = rtc_status.rtc_time.isoformat(sep=" ") if rtc_status.rtc_time else "invalid"
        print(
            f"Witty Pi RTC     : {rtc_str} "
            f"(OS_flag={rtc_status.oscillator_stopped}, valid={rtc_status.valid})"
        )
        if not rtc_status.valid and not allow_no_wittypi:
            ok = False
            print(
                f"  FAIL: {rtc_status.reason} "
                "(check /etc/init.d/wittypi & run sudo ~/wittypi/syncTime.sh then setup_wittypi.sh)"
            )
        elif rtc_status.rtc_time is not None:
            sys_now = datetime.now()
            if sys_now.year >= 2024 and abs((rtc_status.rtc_time - sys_now).total_seconds()) > 300:
                print(
                    f"  WARNING: Witty Pi RTC ({rtc_str}) differs from system time "
                    f"({sys_now.isoformat(sep=' ', timespec='seconds')}) by >5 min"
                )
    init_err = check_wittypi_init_script(wittypi_dir) if not allow_no_wittypi else None
    if init_err:
        ok = False
        print(f"  FAIL: {init_err}")
    if battery.source == "none" and not allow_no_wittypi:
        ok = False
        print("  FAIL: Witty Pi 4 L3V7 not detected on I2C bus 1 (0x08)")
    if alarm_armed is False and not allow_no_wittypi:
        ok = False
        print("  FAIL: Witty Pi startup ALARM1 is NOT armed (run sudo ./scripts/setup_wittypi.sh)")

    if leds.available:
        print(f"NeoPixel ring    : OK (driver={leds.backend}, GPIO={leds.pin_num})")
        leds.illuminate(
            active_indices=cfg.get("active_led_indices"),
            color=tuple(cfg.get("led_color_rgb", DEFAULT_WARM_WHITE)),
            brightness=cfg.get("led_brightness", 0.22),
        )
        time.sleep(0.5)
        leds.off()
    else:
        ok = False
        print(f"NeoPixel ring    : FAIL ({leds.init_error})")

    try:
        import picamera2  # type: ignore  # noqa: F401
        print("Camera driver    : OK (picamera2 available)")
    except ImportError:
        cli = shutil.which("rpicam-jpeg") or shutil.which("libcamera-jpeg")
        if cli:
            print(f"Camera driver    : OK (CLI fallback: {cli})")
        else:
            ok = False
            print("Camera driver    : FAIL (neither picamera2 nor rpicam-jpeg found)")

    health_url = _backend_health_url(cfg["backend_url"])
    try:
        with urllib.request.urlopen(health_url, timeout=6.0) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            print(f"Backend /health  : OK ({health_url} -> {payload})")
            backend_time = _parse_http_date(resp.headers.get("Date"))
            if backend_time is not None:
                drift_s = (datetime.now(timezone.utc) - backend_time).total_seconds()
                if abs(drift_s) > 300:
                    print(
                        f"  WARNING: Pi clock is off by {drift_s:.0f}s from the backend "
                        "(the next capture corrects it)"
                    )
            if not payload.get("has_api_key"):
                ok = False
                print("  WARNING: backend reports has_api_key=false!")
            if payload.get("auth_enabled") and not cfg.get("api_key"):
                ok = False
                print("  WARNING: backend has auth_enabled=true, set AQUATRACK_API_KEY / --api-key!")
    except Exception as exc:
        ok = False
        print(f"Backend /health  : FAIL ({health_url} -> {exc})")

    print(f"=== Result: {'ALL CHECKS PASSED' if ok else 'ISSUES DETECTED'} ===")
    return 0 if ok else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="AquaTrack One-Shot Battery Capture")
    parser.add_argument("--backend-url", default=None, help="Override Docker backend ingest URL")
    parser.add_argument("--api-key", default=None, help="Optional AQUATRACK_API_KEY for backend auth")
    parser.add_argument(
        "--no-shutdown",
        action="store_true",
        help="Do not shut down after pushing photo (for bench testing)",
    )
    parser.add_argument(
        "--preview-loop",
        action="store_true",
        help="Continuously push preview frames (skip_ocr) every 3s for M12 lens focusing",
    )
    parser.add_argument(
        "--configure-wittypi",
        action="store_true",
        help="Apply low-power register settings to Witty Pi 4 L3V7 over I2C and exit",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run non-destructive hardware, LED, camera, and backend health checks and exit",
    )
    parser.add_argument(
        "--allow-no-wittypi",
        action="store_true",
        help="Allow --self-test to pass without Witty Pi HAT attached (bench testing)",
    )
    parser.add_argument(
        "--ensure-alarm",
        action="store_true",
        help="Wait for Witty Pi boot scripts and verify/self-heal ALARM1 over I2C, then exit",
    )
    args = parser.parse_args()

    if args.configure_wittypi:
        ok = configure_wittypi_low_power()
        raise SystemExit(0 if ok else 1)

    if args.ensure_alarm:
        armed = wait_for_wittypi_alarm_ready(max_wait_s=15.0, self_heal=True)
        if not armed:
            logger.critical("Could not verify a future Witty Pi wakeup (ALARM1)")
        raise SystemExit(0 if armed else 1)

    cfg = load_edge_config(
        backend_url_override=args.backend_url,
        api_key_override=args.api_key,
    )
    if (args.backend_url or args.api_key is not None) and not args.self_test:
        save_edge_config(cfg, persist_api_key=args.api_key is not None)

    leds = NeoPixelController(brightness=cfg.get("led_brightness", 0.22))

    if args.self_test:
        try:
            raise SystemExit(
                run_self_test(cfg, leds, allow_no_wittypi=args.allow_no_wittypi)
            )
        finally:
            leds.close()

    if args.preview_loop:
        try:
            run_preview_loop(
                cfg,
                leds,
                backend_url_override=args.backend_url,
                api_key_override=args.api_key,
            )
        finally:
            leds.close()
        return

    maintenance = is_maintenance_mode(args.no_shutdown)

    # Arm hard OS-level timeout watchdog: ONLY raises WatchdogTimeoutError (BaseException)
    # in signal context so no `except Exception` can swallow it and `finally` still cleans up.
    if not maintenance and hasattr(signal, "SIGALRM"):
        def _watchdog_handler(signum: int, frame: Any) -> None:
            raise WatchdogTimeoutError(
                f"Hard {MAX_RUNTIME_SECONDS}s runtime watchdog expired"
            )

        signal.signal(signal.SIGALRM, _watchdog_handler)
        signal.alarm(MAX_RUNTIME_SECONDS)

    had_error = False
    try:
        # Read battery voltage & temperature while LEDs and camera are idle (minimal load sag)
        battery = read_battery_status()
        logger.info(
            "Witty Pi status: voltage=%s V, percent=%s%%, mode=%s, temp=%s C",
            battery.voltage,
            battery.percent,
            battery.power_mode,
            battery.temperature_c,
        )

        # Wait briefly if Wi-Fi DHCP is still coming up after cold boot
        wait_for_network_ready(cfg["backend_url"], max_wait_s=12.0)

        jpeg_data = capture_still_jpeg(cfg, leds)
        logger.info("Captured JPEG (%d bytes), pushing to %s", len(jpeg_data), cfg["backend_url"])
        response = post_multipart_ingest(
            url=cfg["backend_url"],
            jpeg_bytes=jpeg_data,
            battery_voltage=battery.voltage,
            battery_percent=battery.percent,
            power_mode=battery.power_mode,
            temperature_c=battery.temperature_c,
            api_key=cfg.get("api_key") or None,
        )
        logger.info("Ingest result: %s", response.get("status"))
        sync_clock_from_backend(cfg["backend_url"])

        remote_cfg = response.get("edge_config")
        if isinstance(remote_cfg, dict):
            old_wake = cfg.get("wake_interval_minutes")
            cfg.update(remote_cfg)
            if not sync_wittypi_schedule_if_changed(
                old_wake, remote_cfg.get("wake_interval_minutes")
            ):
                cfg["wake_interval_minutes"] = old_wake
            save_edge_config(cfg, persist_api_key=args.api_key is not None)
    except WatchdogTimeoutError as exc:
        had_error = True
        logger.error("%s! Turning LEDs off and initiating safe shutdown.", exc)
    except Exception as exc:
        had_error = True
        logger.error("Capture/push failed: %s", exc)
    finally:
        if hasattr(signal, "SIGALRM"):
            signal.alarm(0)
        leds.close()

    if maintenance:
        logger.info("Maintenance mode active; skipping system shutdown.")
        if had_error:
            raise SystemExit(1)
        return

    if not safe_shutdown() or had_error:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
