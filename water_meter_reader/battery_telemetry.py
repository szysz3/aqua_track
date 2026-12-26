import calendar
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

logger = logging.getLogger(__name__)

WITTYPI_I2C_ADDR = 0x08
WITTYPI4_L3V7_FW_ID = 0x37

# Witty Pi 4 / 4 L3V7 Register Map (from UUGear WittyPi4 firmware)
REG_FIRMWARE_ID = 0
REG_VOLTAGE_IN_I = 1
REG_VOLTAGE_IN_D = 2
REG_POWER_MODE = 7            # L3V7 (0x37): 0 = USB-C 5V, 2 = 3.7V LiPo Battery; standard WP4: 1 = DC IN
REG_CONF_PULSE_INTERVAL = 18  # Valid range: 1-20 seconds
REG_CONF_LOW_VOLTAGE = 19     # V * 10 (e.g. 32 = 3.2V cutoff)
REG_CONF_BLINK_LED = 20       # White standby LED blink duration ms (0 = disabled)
REG_CONF_RECOVERY_VOLTAGE = 22  # On L3V7 (0x37): binary 0/1 (auto-boot on USB-C 5V); on standard WP4: V * 10
REG_CONF_DUMMY_LOAD = 23      # Dummy load duration ms (0 = disabled)
REG_CONF_SECOND_ALARM1 = 27   # Startup alarm second (BCD; 0x00 when cleared, 0x80 = wildcard)
REG_CONF_MINUTE_ALARM1 = 28   # Startup alarm minute (BCD; 0x00 when cleared, 0x80 = wildcard)
REG_CONF_HOUR_ALARM1 = 29     # Startup alarm hour (BCD; 0x00 when cleared, 0x80 = wildcard)
REG_CONF_DAY_ALARM1 = 30      # Startup alarm day (BCD 0x01-0x31, 0x80 = wildcard; 0x00 = UNSET/disabled)
REG_LM75B_TEMPERATURE = 50    # Onboard LM75B temperature sensor (0x32)
REG_RTC_SECONDS = 58          # PCF85063A seconds (BCD, mask 0x7F; bit 7 0x80 = OS oscillator-stop flag)
REG_RTC_MINUTES = 59          # PCF85063A minutes (BCD, mask 0x7F)
REG_RTC_HOURS = 60            # PCF85063A hours (BCD, mask 0x3F)
REG_RTC_DAYS = 61             # PCF85063A RTC day-of-month (BCD, mask 0x3F)
REG_RTC_WEEKDAYS = 62         # PCF85063A RTC weekday
REG_RTC_MONTHS = 63           # PCF85063A RTC month (BCD, mask 0x1F)
REG_RTC_YEARS = 64            # PCF85063A RTC year 00-99 (BCD)
MIN_VALID_RTC_YEAR = 24       # Treat years before 2024 as unsynced (e.g. 0000-01-01)


@dataclass
class BatteryStatus:
    voltage: Optional[float]
    percent: Optional[float]
    power_mode: str = "unknown"  # "battery", "usb_5v", or "unknown"
    temperature_c: Optional[float] = None
    source: str = "none"
    firmware_id: Optional[int] = None


@dataclass
class WittyPiRTCStatus:
    rtc_time: Optional[datetime]
    oscillator_stopped: bool
    valid: bool
    reason: Optional[str] = None


def _voltage_to_lipo_percent(voltage_under_load: float, sag_comp_v: float = 0.04) -> float:
    """
    Converts measured 1S LiPo voltage (under Pi Zero 2 W idle load ~245mA) to
    resting State-of-Charge %, compensating ~40 mV of JST-PH 2.0 wire/connector drop.
    """
    v_rest = voltage_under_load + sag_comp_v
    if v_rest >= 4.18:
        return 100.0
    if v_rest <= 3.20:
        return 0.0

    # Empirical 1S LiPo pouch cell OCV curve (3.20V = 0% safe cutoff, 4.18V = 100%)
    points = [
        (3.20, 0.0),
        (3.35, 5.0),
        (3.50, 14.0),
        (3.62, 28.0),
        (3.70, 45.0),
        (3.77, 62.0),
        (3.85, 75.0),
        (3.95, 86.0),
        (4.05, 94.0),
        (4.18, 100.0),
    ]
    for i in range(len(points) - 1):
        v_low, p_low = points[i]
        v_high, p_high = points[i + 1]
        if v_low <= v_rest <= v_high:
            ratio = (v_rest - v_low) / (v_high - v_low)
            return round(p_low + ratio * (p_high - p_low), 1)
    return 50.0


def _decode_lm75b_word(raw_word: int) -> Optional[float]:
    """Decodes SMBus 16-bit word from LM75B (first byte = signed int °C, second byte >> 5 = 0.125°C)."""
    msb = raw_word & 0xFF
    lsb = (raw_word >> 8) & 0xFF
    raw_11bit = (msb << 3) | (lsb >> 5)
    if raw_11bit & 0x400:  # negative 11-bit two's complement
        raw_11bit -= 0x800
    temp_c = round(raw_11bit * 0.125, 2)
    if -35.0 <= temp_c <= 75.0:
        return temp_c
    return None


def read_battery_status(i2c_bus: int = 1) -> BatteryStatus:
    """
    Reads battery voltage (V), percentage (%), power source ('battery' vs 'usb_5v'),
    and ambient garage pipe temperature (°C) from Witty Pi 4 L3V7 at I2C 0x08.
    """
    try:
        import smbus2  # type: ignore
    except ImportError:
        logger.debug("smbus2 not installed; skipping I2C battery telemetry")
        return BatteryStatus(voltage=None, percent=None, source="none")

    try:
        bus = smbus2.SMBus(i2c_bus)
    except Exception as exc:
        logger.debug("Could not open I2C bus %d: %s", i2c_bus, exc)
        return BatteryStatus(voltage=None, percent=None, source="none")

    try:
        fw_id = bus.read_byte_data(WITTYPI_I2C_ADDR, REG_FIRMWARE_ID)
        if fw_id == 0 or fw_id == 0xFF:
            return BatteryStatus(voltage=None, percent=None, source="none")

        v_int = bus.read_byte_data(WITTYPI_I2C_ADDR, REG_VOLTAGE_IN_I)
        v_dec = bus.read_byte_data(WITTYPI_I2C_ADDR, REG_VOLTAGE_IN_D)
        pwr_mode_raw = bus.read_byte_data(WITTYPI_I2C_ADDR, REG_POWER_MODE)
        v_in = round(float(v_int) + float(v_dec) / 100.0, 3)

        temp_c: Optional[float] = None
        try:
            raw_temp = bus.read_word_data(WITTYPI_I2C_ADDR, REG_LM75B_TEMPERATURE)
            temp_c = _decode_lm75b_word(raw_temp)
        except Exception:
            pass

        # Determine if powered by USB-C 5V vs 3.7V LiPo battery
        if pwr_mode_raw == 0 or v_in >= 4.40:
            return BatteryStatus(
                voltage=v_in,
                percent=None,  # On 5V USB power, V_in is ~5V rail, not LiPo cell voltage
                power_mode="usb_5v",
                temperature_c=temp_c,
                source="wittypi4_l3v7",
                firmware_id=fw_id,
            )

        if 2.80 <= v_in < 4.40:
            return BatteryStatus(
                voltage=v_in,
                percent=_voltage_to_lipo_percent(v_in),
                power_mode="battery",
                temperature_c=temp_c,
                source="wittypi4_l3v7",
                firmware_id=fw_id,
            )

    except Exception as exc:
        logger.debug("Witty Pi 4 L3V7 I2C read failed: %s", exc)
    finally:
        try:
            bus.close()
        except Exception:
            pass

    return BatteryStatus(voltage=None, percent=None, source="none")


def configure_wittypi_low_power(
    i2c_bus: int = 1,
    low_voltage_cutoff: float = 3.2,
    recovery_voltage: float = 3.7,
    l3v7_auto_boot_on_usb: bool = False,
) -> bool:
    """
    Configures Witty Pi 4 L3V7 I2C registers for maximum 10,000 mAh LiPo battery life:
      - Disables white standby LED blinking (REG 20 = 0)
      - Disables USB power-bank dummy load (REG 23 = 0)
      - Sets standby pulse interval to max documented 20s (REG 18 = 20)
      - Sets safe hardware low-voltage cutoff at 3.2V (REG 19 = 32)
      - On Witty Pi 4 L3V7 (fw_id == 0x37), REG 22 is a binary toggle (0/1) for
        auto-booting when USB-C 5V is connected (set to 0 so garage power-bank
        charging does not wake the Pi unnecessarily). On standard Witty Pi 4,
        writes `recovery_voltage * 10`.
    """
    try:
        import smbus2  # type: ignore

        bus = smbus2.SMBus(i2c_bus)
        try:
            fw_id = bus.read_byte_data(WITTYPI_I2C_ADDR, REG_FIRMWARE_ID)
            if fw_id == 0 or fw_id == 0xFF:
                logger.warning("Witty Pi 4 not detected at I2C 0x%02X (fw_id=0x%02X)", WITTYPI_I2C_ADDR, fw_id)
                return False

            bus.write_byte_data(WITTYPI_I2C_ADDR, REG_CONF_BLINK_LED, 0)
            bus.write_byte_data(WITTYPI_I2C_ADDR, REG_CONF_DUMMY_LOAD, 0)
            bus.write_byte_data(WITTYPI_I2C_ADDR, REG_CONF_PULSE_INTERVAL, 20)
            bus.write_byte_data(
                WITTYPI_I2C_ADDR,
                REG_CONF_LOW_VOLTAGE,
                int(round(low_voltage_cutoff * 10)),
            )

            if fw_id == WITTYPI4_L3V7_FW_ID:
                recovery_val = 1 if l3v7_auto_boot_on_usb else 0
                bus.write_byte_data(WITTYPI_I2C_ADDR, REG_CONF_RECOVERY_VOLTAGE, recovery_val)
                logger.info(
                    "Configured Witty Pi 4 L3V7 (fw=0x%02X): LED=off, dummy_load=off, pulse=20s, LV=%.1fV, usb_autoboot=%d",
                    fw_id,
                    low_voltage_cutoff,
                    recovery_val,
                )
            else:
                recovery_val = int(round(recovery_voltage * 10))
                bus.write_byte_data(WITTYPI_I2C_ADDR, REG_CONF_RECOVERY_VOLTAGE, recovery_val)
                logger.info(
                    "Configured Witty Pi 4 (fw=0x%02X): LED=off, dummy_load=off, pulse=20s, LV=%.1fV, recovery=%.1fV",
                    fw_id,
                    low_voltage_cutoff,
                    recovery_voltage,
                )
            return True
        finally:
            bus.close()
    except Exception as exc:
        logger.warning("Could not configure Witty Pi 4 L3V7 registers: %s", exc)
        return False


def _bcd_to_int(val: int) -> Optional[int]:
    hi = (val >> 4) & 0x0F
    lo = val & 0x0F
    if hi > 9 or lo > 9:
        return None
    return hi * 10 + lo


def _seconds_until_next_monthly_alarm(
    now_dt: datetime,
    day: int,
    hour: int,
    minute: int,
    second: int,
) -> Optional[float]:
    """
    Returns seconds from `now_dt` until the next occurrence of a day-of-month alarm
    `(day, hour, minute, second)` (matching PCF85063A RTC semantics across month rolls).
    """
    year, month = now_dt.year, now_dt.month
    for offset in range(13):
        m_total = (month - 1) + offset
        cand_year = year + (m_total // 12)
        cand_month = (m_total % 12) + 1
        max_day = calendar.monthrange(cand_year, cand_month)[1]
        if day > max_day:
            continue
        cand = datetime(cand_year, cand_month, day, hour, minute, second)
        delta_s = (cand - now_dt.replace(tzinfo=None)).total_seconds()
        if delta_s > 0:
            return delta_s
    return None


def _check_alarm1_registers(
    s_reg: int,
    m_reg: int,
    h_reg: int,
    d_reg: int,
    require_future: bool = False,
    now_dhms: Optional[tuple] = None,
    now_dt: Optional[datetime] = None,
    max_future_days: Optional[float] = 7.0,
) -> bool:
    regs = (s_reg, m_reg, h_reg, d_reg)
    # Witty Pi 4 `clear_startup_time` writes 0x00 to regs 27..31 (day 0 or 0xFF is never valid).
    if d_reg in (0x00, 0xFF) or any(r == 0xFF for r in regs) or all(r == 0x00 for r in regs):
        return False
    if not any((r & 0x80) == 0 for r in regs):
        return False
    if not require_future:
        return True

    # Wildcarded day/hour/minute alarms recur automatically; only validate fixed dated alarms
    # against current time to detect a stale ALARM1 that already fired on this wakeup.
    if any((r & 0x80) != 0 for r in regs):
        return True

    day = _bcd_to_int(d_reg)
    hour = _bcd_to_int(h_reg)
    minute = _bcd_to_int(m_reg)
    second = _bcd_to_int(s_reg)
    if (
        day is None
        or hour is None
        or minute is None
        or second is None
        or not (1 <= day <= 31 and 0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59)
    ):
        return False

    if now_dt is None and now_dhms is None:
        now_dt = datetime.now()
        now_dhms = (now_dt.day, now_dt.hour, now_dt.minute, now_dt.second)
    elif now_dt is not None and now_dhms is None:
        now_dhms = (now_dt.day, now_dt.hour, now_dt.minute, now_dt.second)

    assert now_dhms is not None
    cur_day, cur_h, cur_m, cur_s = now_dhms
    if day == cur_day and (hour, minute, second) <= (cur_h, cur_m, cur_s):
        return False

    # Reject stale dated alarms from an earlier day of the month (which wrap ~28-31 days
    # into next month on PCF85063A instead of waking on schedule).
    if max_future_days is not None and max_future_days > 0:
        if now_dt is not None:
            wait_s = _seconds_until_next_monthly_alarm(now_dt, day, hour, minute, second)
            if wait_s is None or (wait_s / 86400.0) > max_future_days:
                return False
        else:
            days_ahead = (day - cur_day) % 31
            if days_ahead == 0 and (hour, minute, second) <= (cur_h, cur_m, cur_s):
                days_ahead = 31
            if days_ahead > max_future_days:
                return False

    return True


def _read_rtc_status_from_bus(bus) -> WittyPiRTCStatus:
    raw_s = bus.read_byte_data(WITTYPI_I2C_ADDR, REG_RTC_SECONDS)
    raw_m = bus.read_byte_data(WITTYPI_I2C_ADDR, REG_RTC_MINUTES)
    raw_h = bus.read_byte_data(WITTYPI_I2C_ADDR, REG_RTC_HOURS)
    raw_d = bus.read_byte_data(WITTYPI_I2C_ADDR, REG_RTC_DAYS)
    raw_mo = bus.read_byte_data(WITTYPI_I2C_ADDR, REG_RTC_MONTHS)
    raw_y = bus.read_byte_data(WITTYPI_I2C_ADDR, REG_RTC_YEARS)

    oscillator_stopped = bool(raw_s & 0x80)
    rtc_s = _bcd_to_int(raw_s & 0x7F)
    rtc_m = _bcd_to_int(raw_m & 0x7F)
    rtc_h = _bcd_to_int(raw_h & 0x3F)
    rtc_d = _bcd_to_int(raw_d & 0x3F)
    rtc_mo = _bcd_to_int(raw_mo & 0x1F)
    rtc_y = _bcd_to_int(raw_y)

    rtc_dt: Optional[datetime] = None
    if (
        rtc_y is not None
        and rtc_mo is not None
        and rtc_d is not None
        and rtc_h is not None
        and rtc_m is not None
        and rtc_s is not None
    ):
        try:
            rtc_dt = datetime(2000 + rtc_y, rtc_mo, rtc_d, rtc_h, rtc_m, rtc_s)
        except ValueError:
            rtc_dt = None

    if oscillator_stopped:
        return WittyPiRTCStatus(
            rtc_time=rtc_dt,
            oscillator_stopped=True,
            valid=False,
            reason="RTC oscillator-stop (OS) flag is set (backup power lost or RTC never initialized)",
        )
    if rtc_dt is None:
        return WittyPiRTCStatus(
            rtc_time=None,
            oscillator_stopped=False,
            valid=False,
            reason="RTC date/time registers contain invalid BCD values",
        )
    if rtc_y is None or rtc_y < MIN_VALID_RTC_YEAR:
        return WittyPiRTCStatus(
            rtc_time=rtc_dt,
            oscillator_stopped=False,
            valid=False,
            reason=f"RTC year {rtc_dt.year} looks unsynced (expected >= {2000 + MIN_VALID_RTC_YEAR})",
        )
    return WittyPiRTCStatus(
        rtc_time=rtc_dt,
        oscillator_stopped=False,
        valid=True,
        reason=None,
    )


def read_wittypi_rtc_status(i2c_bus: int = 1) -> Optional[WittyPiRTCStatus]:
    """
    Reads Witty Pi 4 L3V7's PCF85063A RTC registers (58..64) over I2C (`0x08`) and checks
    both the Oscillator-Stop (`OS`, bit 7 of REG 58) integrity flag and year sanity.
    Returns `None` if I2C / Witty Pi is unavailable.
    """
    try:
        import smbus2  # type: ignore

        bus = smbus2.SMBus(i2c_bus)
        try:
            fw_id = bus.read_byte_data(WITTYPI_I2C_ADDR, REG_FIRMWARE_ID)
            if fw_id == 0 or fw_id == 0xFF:
                return None
            return _read_rtc_status_from_bus(bus)
        finally:
            bus.close()
    except Exception:
        return None


def is_wittypi_startup_alarm_set(
    i2c_bus: int = 1,
    require_future: bool = False,
    now: Optional[datetime] = None,
    max_future_days: Optional[float] = 7.0,
) -> Optional[bool]:
    """
    Checks Witty Pi 4 L3V7's ATtiny841 hardware startup alarm (ALARM1) registers
    over I2C (`0x08`). Returns:
      - `True` if a valid startup alarm is programmed (DAY is 0x01-0x31 BCD or 0x80 wildcard,
        no register is 0xFF, and at least one field is armed; when `require_future=True`,
        also verifies the RTC itself is valid/synced when `now` is omitted and that fixed
        dated alarms are strictly in the future and within `max_future_days`)
      - `False` if ALARM1 is cleared (`0x00`), unprogrammed (`0xFF`), all wildcards (`0x80`),
        or (when `require_future=True`) the RTC OS flag is set / year looks unsynced or
        ALARM1 still holds a past/stale timestamp from a prior wakeup
      - `None` if I2C / Witty Pi is unavailable (e.g. bench testing without HAT)
    """
    try:
        import smbus2  # type: ignore

        bus = smbus2.SMBus(i2c_bus)
        try:
            fw_id = bus.read_byte_data(WITTYPI_I2C_ADDR, REG_FIRMWARE_ID)
            if fw_id == 0 or fw_id == 0xFF:
                return None
            s_reg = bus.read_byte_data(WITTYPI_I2C_ADDR, REG_CONF_SECOND_ALARM1)
            m_reg = bus.read_byte_data(WITTYPI_I2C_ADDR, REG_CONF_MINUTE_ALARM1)
            h_reg = bus.read_byte_data(WITTYPI_I2C_ADDR, REG_CONF_HOUR_ALARM1)
            d_reg = bus.read_byte_data(WITTYPI_I2C_ADDR, REG_CONF_DAY_ALARM1)

            now_dhms: Optional[tuple] = None
            now_dt: Optional[datetime] = None
            if require_future:
                if now is not None:
                    now_dt = now
                    now_dhms = (now.day, now.hour, now.minute, now.second)
                else:
                    # Prefer Witty Pi's own RTC clock (local time), rejecting unsynced/OS-flagged RTCs
                    try:
                        rtc_status = _read_rtc_status_from_bus(bus)
                    except Exception:
                        rtc_status = None
                    if rtc_status is not None:
                        if not rtc_status.valid or rtc_status.rtc_time is None:
                            return False
                        now_dt = rtc_status.rtc_time
                        now_dhms = (now_dt.day, now_dt.hour, now_dt.minute, now_dt.second)

            return _check_alarm1_registers(
                s_reg,
                m_reg,
                h_reg,
                d_reg,
                require_future=require_future,
                now_dhms=now_dhms,
                now_dt=now_dt,
                max_future_days=max_future_days,
            )
        finally:
            bus.close()
    except Exception:
        return None


def _int_to_bcd(val: int) -> int:
    return ((val // 10) << 4) | (val % 10)


def _write_rtc_time(bus, dt: datetime) -> None:
    """Writes `dt` to the RTC like UUGear's `system_to_rtc` (also clears the oscillator-stop flag)."""
    for reg, val in (
        (REG_RTC_SECONDS, dt.second),
        (REG_RTC_MINUTES, dt.minute),
        (REG_RTC_HOURS, dt.hour),
        (REG_RTC_DAYS, dt.day),
        (REG_RTC_WEEKDAYS, dt.isoweekday()),
        (REG_RTC_MONTHS, dt.month),
        (REG_RTC_YEARS, dt.year % 100),
    ):
        bus.write_byte_data(WITTYPI_I2C_ADDR, reg, _int_to_bcd(val))


def set_wittypi_rtc(dt: datetime, i2c_bus: int = 1, attempts: int = 3) -> bool:
    """Sets the RTC to `dt` (naive local time). Returns True only when it reads back intact."""
    try:
        import smbus2  # type: ignore
    except ImportError:
        return False

    for attempt in range(1, attempts + 1):
        try:
            bus = smbus2.SMBus(i2c_bus)
            try:
                _write_rtc_time(bus, dt)
                rtc = _read_rtc_status_from_bus(bus)
                if (
                    not rtc.valid
                    or rtc.rtc_time is None
                    or abs((rtc.rtc_time - dt).total_seconds()) > 5
                ):
                    raise OSError(f"RTC read-back mismatch ({rtc.rtc_time})")
                return True
            finally:
                bus.close()
        except Exception as exc:
            logger.warning("RTC write %d/%d failed: %s", attempt, attempts, exc)
            if attempt < attempts:
                time.sleep(0.4)
    return False


def arm_wittypi_startup_alarm(
    minutes_from_now: int, i2c_bus: int = 1, attempts: int = 3
) -> bool:
    """
    Last-resort wakeup: programs ALARM1 directly over I2C, `minutes_from_now` after the RTC's
    own clock, without relying on UUGear's scripts. Sets an invalid RTC from system time first,
    because current UUGear releases (v4.24) no longer ship `syncTime.sh`.

    Uses the same registers and BCD format as UUGear's `set_startup_time`; the firmware clears
    its "already triggered" flag on write. Returns True only when the registers read back intact.
    """
    try:
        import smbus2  # type: ignore
    except ImportError:
        logger.error("smbus2 not installed; cannot program ALARM1 directly")
        return False

    for attempt in range(1, attempts + 1):
        try:
            bus = smbus2.SMBus(i2c_bus)
            try:
                fw_id = bus.read_byte_data(WITTYPI_I2C_ADDR, REG_FIRMWARE_ID)
                if fw_id == 0 or fw_id == 0xFF:
                    raise OSError(f"Witty Pi not detected (fw_id=0x{fw_id:02X})")

                rtc = _read_rtc_status_from_bus(bus)
                if not rtc.valid:
                    system_now = datetime.now()
                    if system_now.year < 2000 + MIN_VALID_RTC_YEAR:
                        logger.error("RTC and system clock are both unset; cannot program ALARM1")
                        return False
                    _write_rtc_time(bus, system_now)
                    rtc = _read_rtc_status_from_bus(bus)
                if not rtc.valid or rtc.rtc_time is None:
                    raise OSError(f"RTC still invalid after sync ({rtc.reason})")

                alarm = rtc.rtc_time + timedelta(minutes=minutes_from_now)
                regs = {
                    REG_CONF_SECOND_ALARM1: _int_to_bcd(alarm.second),
                    REG_CONF_MINUTE_ALARM1: _int_to_bcd(alarm.minute),
                    REG_CONF_HOUR_ALARM1: _int_to_bcd(alarm.hour),
                    REG_CONF_DAY_ALARM1: _int_to_bcd(alarm.day),
                }
                for reg, val in regs.items():
                    bus.write_byte_data(WITTYPI_I2C_ADDR, reg, val)
                if any(bus.read_byte_data(WITTYPI_I2C_ADDR, r) != v for r, v in regs.items()):
                    raise OSError("ALARM1 read-back mismatch")
                logger.warning("Programmed ALARM1 directly over I2C for %s", alarm)
                return True
            finally:
                bus.close()
        except Exception as exc:
            logger.warning("Direct ALARM1 write %d/%d failed: %s", attempt, attempts, exc)
            if attempt < attempts:
                time.sleep(0.4)
    return False
