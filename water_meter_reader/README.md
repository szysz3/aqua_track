# AquaTrack Edge Client (Raspberry Pi Zero 2 W)

One-shot battery capture client for **Raspberry Pi Zero 2 W + HQ Camera (IMX477 / Arducam M12) + 16-LED NeoPixel Ring (`WCMCU-2812B-16`) + UUGear Witty Pi 4 L3V7 + 3.7 V 10,000 mAh LiPo**.

See [hardware/WIRING.md](../hardware/WIRING.md) for electrical connections and [backend/README.md](../backend/README.md) for the Docker API.

## How It Works

1. **Low-power standby (`~0.30 mA`)**: Between wakes, Witty Pi 4 L3V7 cuts the 5V boost rail (`0.00 mA` NeoPixel standby draw). [scripts/setup_wittypi.sh](scripts/setup_wittypi.sh) disables the standby LED (`REG 20 = 0`) and dummy load (`REG 23 = 0`), sets pulse interval to `20 s` (`REG 18 = 20`), sets a `3.2 V` LiPo cutoff (`REG 19 = 32`), and on L3V7 (`fw 0x37`) sets `REG 22 = 0` so plugging in USB-C charges the LiPo without booting the Pi.
2. **Direct GPIO 18 NeoPixel control ([led.py](led.py))**: Drives `rpi_ws281x` on `GPIO 18` (`PWM0`, DMA channel 10). Requires running as `root` (`/dev/mem`) and setting `dtparam=audio=off` in `/boot/firmware/config.txt` (applied by [scripts/optimize_battery_pi.sh](scripts/optimize_battery_pi.sh)).
3. **Dark-garage capture ([capture_and_push.py](capture_and_push.py))**: Illuminates 6 asymmetric warm-white LEDs (`[1, 2, 3, 12, 13, 14]` at `22%`) before starting Picamera2, locks indoor AWB and centre-weighted AE (`EV -0.4`), checks central dial luminance in memory, and takes 1 corrective bracketed frame if clipped or dark.
4. **I2C telemetry and remote config sync ([battery_telemetry.py](battery_telemetry.py))**: Reads Witty Pi voltage, load-compensated 1S LiPo `%` (`None` on USB-5V), `power_mode`, and `LM75B` temperature (`°C`). Reuses one `X-Capture-Id` across upload retries (no retry on `4xx`) and syncs `edge_config` from the backend (including `wake_interval_minutes` → `schedule.wpi`, while respecting custom non-AquaTrack schedules). After each upload it also compares the system clock and RTC with the backend's HTTP `Date` header and, if either is off by more than `30 s`, corrects both and reschedules `ALARM1`. UUGear's `daemon.sh` turns NTP off, so nothing else fixes the clock after the LiPo was unplugged. Keep the Docker host's own clock synced.
5. **Triple-guarded shutdown**: Waits for Witty Pi boot scripts (`syncTime.sh`, `beforeScript.sh`, `runScript.sh`) and verifies a valid RTC plus a **future** `ALARM1` over I2C before calling `sudo shutdown -h now`. If it is missing or unreadable, it re-runs the Witty Pi scheduler, then programs the RTC and `ALARM1` directly. If that fails too, it leaves shutdown to `ExecStopPost`, which tries again and then powers off to protect the battery. Backed by an `85 s` `SIGALRM` watchdog (`BaseException`) and systemd `TimeoutStartSec=120` + `ExecStopPost` (`--ensure-alarm` + shell fallback).

> **LiPo polarity warning:** Before plugging the 10,000 mAh LiPo into Witty Pi 4 L3V7, verify red (`+`) and black (`-`) on the JST-PH 2.0 plug match the board's `+`/`-` silkscreen. Many third-party packs have reversed pins.

**GPIO summary** (zero overlap with Witty Pi): NeoPixel `5V` → Pin 2 or 4 (switched rail, never direct to LiPo), `GND` → Pin 6 or 9, `DI` → Pin 12 (`GPIO 18`). Full pinout in [hardware/WIRING.md](../hardware/WIRING.md).

## Provisioning

**Prerequisites:** Raspberry Pi OS Lite (Bookworm or Trixie) with Wi-Fi and SSH configured, and the Docker backend running on a static LAN IP.

### Remote from Mac / Linux Host (Over SSH)

[scripts/deploy_to_rpi.sh](scripts/deploy_to_rpi.sh) syncs `water_meter_reader/` via tar-over-SSH (no `git` or `rsync` required on the Pi), runs [scripts/setup_rpi.sh](scripts/setup_rpi.sh), auto-reboots if boot overlays change, and runs hardware + backend `--self-test` (omit `--backend-url` if running directly on the Docker host):

```bash
./water_meter_reader/scripts/deploy_to_rpi.sh <pi_user>@<pi_host> --backend-url http://<DOCKER_HOST_IP>:8080

# Useful flags:
#   --api-key <token>     Override AQUATRACK_API_KEY (auto-read from backend/.env; sent via 0600 temp file)
#   --preview             Launch 3s live M12 lens focus loop after self-test
#   --test-ocr            Run 1 live capture + OCR push (--no-shutdown)
#   --enable-service      Install & enable aquatrack-oneshot.service (keeps maintenance mode active)
#   --sync-only           Sync water_meter_reader/ code only and exit
#   --allow-no-wittypi    Bench test without Witty Pi 4 L3V7 attached
#   --remote-dir <path>   Target repo dir on Pi (default: ~/aqua_track)
#   --ssh-port <port> | --ssh-key <path> | --no-reboot-wait
```

### Local on the Raspberry Pi

Run [scripts/setup_rpi.sh](scripts/setup_rpi.sh) directly on the Pi (idempotent; re-run after rebooting if overlays changed). Pass `--skip-wittypi-install` if you prefer inspecting and installing UUGear's Witty Pi 4 software manually first:

```bash
cd ~/aqua_track/water_meter_reader
./scripts/setup_rpi.sh --backend-url http://<DOCKER_HOST_IP>:8080
```

### Manual Setup

```bash
touch /tmp/aquatrack_maintenance
sudo apt update && sudo apt install -y \
  python3-picamera2 python3-venv python3-dev build-essential python3-smbus2 python3-pil i2c-tools git
sudo raspi-config nonint do_i2c 0

# Install UUGear Witty Pi 4 into ~/wittypi
cd ~ && wget https://www.uugear.com/repo/WittyPi4/install.sh && sudo sh install.sh

# Clone repository (skip if already synced via deploy_to_rpi.sh)
git clone https://github.com/szysz3/aqua_track.git ~/aqua_track

# Create virtualenv exposing apt python3-picamera2
cd ~/aqua_track/water_meter_reader
python3 -m venv aqua_env --system-site-packages
aqua_env/bin/pip install --upgrade pip && aqua_env/bin/pip install -r requirements.txt

chmod +x led.py capture_and_push.py scripts/*.sh
./scripts/optimize_battery_pi.sh
sudo reboot
```

After rebooting (keep maintenance mode active), program Witty Pi registers and the 3-hour schedule:

```bash
touch /tmp/aquatrack_maintenance
cd ~/aqua_track/water_meter_reader
sudo ./scripts/setup_wittypi.sh
```

## CLI Reference and Bench Testing

### `capture_and_push.py` Flags

| Flag | Description |
| :--- | :--- |
| `--backend-url <url>` | Override `/api/meter/ingest` URL (persisted to `edge_config.json` unless `--self-test`) |
| `--api-key <token>` | Optional `AQUATRACK_API_KEY` (explicit CLI flag saves to `edge_config.json` `0600`; env keys from `/etc/aquatrack/env` are never written there) |
| `--self-test` | Non-destructive check of Witty Pi I2C (`fw=0x37`, voltage, temp, RTC, `ALARM1`), `/etc/init.d/wittypi`, NeoPixel ring, camera driver, and backend `/health` |
| `--allow-no-wittypi` | Allow `--self-test` to pass without Witty Pi attached |
| `--preview-loop` | Upload `skip_ocr=true` frames every 3 s to `/setup` for M12 lens focusing |
| `--no-shutdown` | Run 1 full capture + OCR push without halting afterward |
| `--configure-wittypi` | Write low-power I2C registers to Witty Pi 4 L3V7 and exit |
| `--ensure-alarm` | Wait for Witty Pi boot scripts and verify/self-heal a future `ALARM1`, then exit (`1` if no wakeup could be verified) |

### Bench Commands

```bash
cd ~/aqua_track/water_meter_reader

# Test 6 anti-glare NeoPixels (2.5s warm-white flash)
sudo ./aqua_env/bin/python led.py --test

# Full hardware + backend self-test
sudo ./aqua_env/bin/python capture_and_push.py --self-test

# Live M12 lens focusing (watch http://<DOCKER_HOST_IP>:8080/setup)
sudo ./aqua_env/bin/python capture_and_push.py --preview-loop

# Single end-to-end OCR push without shutdown
sudo ./aqua_env/bin/python capture_and_push.py --no-shutdown
```

## Switching to Autonomous Battery Mode

1. Charge the 10,000 mAh LiPo to 100% via Witty Pi's USB-C port (green/`FULL` LED), then unplug USB-C.
2. Deploy/verify on battery and enable `aquatrack-oneshot.service`:
   ```bash
   # From Mac/Docker host:
   ./water_meter_reader/scripts/deploy_to_rpi.sh <pi_user>@<pi_host> --backend-url http://<DOCKER_HOST_IP>:8080 --enable-service
   ```
   *(Or on the Pi: `sudo ./scripts/setup_wittypi.sh`, `sudo ./aqua_env/bin/python capture_and_push.py --self-test`, and `sudo ./scripts/install_service.sh --backend-url http://<DOCKER_HOST_IP>:8080/api/meter/ingest`.)*
   Confirm `--self-test` reports `fw=0x37`, `mode=battery`, valid LiPo `V`/`%`, and `ALARM1_armed=True`.
3. Remove all maintenance flags and power off cleanly:
   ```bash
   sudo ~/aqua_track/water_meter_reader/aqua_env/bin/python ~/aqua_track/water_meter_reader/capture_and_push.py --ensure-alarm \
     && sudo rm -f /tmp/aquatrack_maintenance /boot/firmware/aquatrack_maintenance /boot/aquatrack_maintenance \
     && sudo shutdown -h now
   ```
   `--ensure-alarm` stops the command if no future wakeup is armed; shutting down without one would leave the Pi off.
4. Verify the cycle: ~15–20 s after halt, all Pi and Witty Pi LEDs should go dark (5V rail cut). On the next scheduled wake (default 3h; or temporarily set `wake_interval_minutes=10` in `/setup` to test sooner), confirm Home Assistant shows `power_mode = battery`, a live battery `%`, and a clean halt ~30–40 s later.

## Maintenance Mode

`capture_and_push.py` checks maintenance flags (`/boot/firmware/aquatrack_maintenance`, `/boot/aquatrack_maintenance`, `/tmp/aquatrack_maintenance`, or `AQUATRACK_MAINTENANCE=1`) **once at startup**, then halts after capture (~25–30 s). Creating `/tmp/aquatrack_maintenance` over SSH after boot can race startup — using the microSD boot partition is the reliable method.

### Entering Maintenance Mode (microSD Card)

1. Confirm the Pi is halted (all Pi and Witty Pi LEDs dark) and USB-C is unplugged.
2. Insert the microSD card into your computer and create an empty file named `aquatrack_maintenance` (no extension) at the root of the boot partition (`bootfs`):
   ```bash
   # macOS example (adjust volume name if needed):
   touch /Volumes/bootfs/aquatrack_maintenance && diskutil eject /Volumes/bootfs
   ```
3. Reinsert the microSD card and short-tap the **Witty Pi push button** to boot (USB-C alone does not boot because `REG 22 = 0`; do not plug USB power directly into the Pi Zero 2 W while Witty Pi is attached).
   - If the button does not wake the Pi (MCU latched or weak USB-C supply), disconnect both USB-C and the LiPo JST-PH 2.0 plug for ~30 s, reconnect, and tap the button again. *(L3V7 has no coin cell, so this resets the RTC; the next successful capture sets it again from the backend.)*
4. SSH in normally. The boot-partition flag persists across reboots until removed.

### Exiting Maintenance Mode

1. If the LiPo was disconnected during maintenance, halt first (`sudo shutdown -h now`), wait for dark LEDs, reconnect the LiPo, unplug USB-C, and tap the Witty Pi button to boot on battery.
2. Verify `--self-test` reports `fw=0x37`, `mode=battery`, and `ALARM1_armed=True`.
3. Remove all maintenance flags and halt:
   ```bash
   sudo ~/aqua_track/water_meter_reader/aqua_env/bin/python ~/aqua_track/water_meter_reader/capture_and_push.py --ensure-alarm \
     && sudo rm -f /tmp/aquatrack_maintenance /boot/firmware/aquatrack_maintenance /boot/aquatrack_maintenance \
     && sudo shutdown -h now
   ```
   `--ensure-alarm` stops the command if no future wakeup is armed; shutting down without one would leave the Pi off.

## Troubleshooting

| Symptom | Likely Cause | Fix |
| :--- | :--- | :--- |
| `NeoPixel unavailable (rpi_ws281x: ...)` | Not running as root, missing `rpi-ws281x`, or onboard audio claiming PWM0 | Run with `sudo`, confirm `dtparam=audio=off` in `/boot/firmware/config.txt` + reboot, test `sudo aqua_env/bin/python led.py --test`. |
| `Witty Pi I2C: source=none` | I2C disabled or HAT not seated | Check `sudo i2cdetect -y 1` (expect `0x08`); enable via `sudo raspi-config nonint do_i2c 0`. |
| Pi halts but Witty Pi keeps 5V on | `enable_uart=1` missing or serial console holding `TXD` | Re-run `./scripts/optimize_battery_pi.sh` and reboot; check `enable_uart=1` and `dtoverlay=disable-bt` in `config.txt`. |
| Pi misses scheduled wake | `ALARM1` unarmed or `wittypi` daemon failed at boot | Run `sudo ./scripts/setup_wittypi.sh`, check `sudo systemctl status wittypi` (verify `/etc/init.d/wittypi` points to `~/wittypi/daemon.sh`, not `/tmp/wittypi`), and re-run `--self-test`. *(Note: after a mid-cycle manual boot, `runScript.sh` schedules the next full boundary.)* |
| `Witty Pi RTC: ... (OS_flag=True, valid=False)` | Both LiPo and USB-C removed, or `syncTime.sh` never ran | Ensure `wittypi` service runs, sync NTP, run `sudo ~/wittypi/syncTime.sh`, then `sudo ./scripts/setup_wittypi.sh`. |
| Wakes at odd times, or `WARNING: Pi clock is off by ...` in `--self-test` | LiPo was unplugged, so the RTC lost its time | Run one capture (`--no-shutdown`); it sets the clock from the backend and reschedules `ALARM1`. |
| Backend unreachable on boot | Slow Wi-Fi association or wrong IP/port | Verify Docker host static IP and `AQUATRACK_PORT`; inspect `sudo journalctl -u aquatrack-oneshot.service -b -1`. |

## Power Budget

Model for Pi Zero 2 W + HQ Camera + 6 NeoPixels @ 22% + Witty Pi 4 L3V7 + 3.7 V 10,000 mAh LiPo (with `optimize_battery_pi.sh` and `setup_wittypi.sh` applied):

- **Per-wake active cycle (~22.5 s ideal; 25–35 s field)**: ~12 s boot/DHCP (`210 mA`), ~2.6 s LED + capture (`312 mA`), ~3.5 s Wi-Fi POST (`230 mA`), ~4.4 s shutdown (`160 mA`) → `1.34 mAh` @ 5 V (`2.08 mAh` @ 3.7 V at `η ≈ 87%`).
- **Standby baseline**: `~0.30 mA` Witty Pi standby (`7.2 mAh/day`) + `~1.5%/mo` LiPo self-discharge (`~5.0 mAh/day`) = `12.2 mAh/day`.
- **Usable capacity**: `8,500 mAh` (85% of 10 Ah at 5–15 °C and `3.2 V` cutoff).

| Wake Interval | Captures / Day | Active Draw | Standby + Self-Discharge | Total Daily Draw | Field-Adjusted Runtime |
| :--- | :---: | :---: | :---: | :---: | :---: |
| 1 hour | 24 | `49.9 mAh/day` | `12.2 mAh/day` | `62.1 mAh/day` | ~3.5–4.5 months |
| 2 hours | 12 | `25.0 mAh/day` | `12.2 mAh/day` | `37.2 mAh/day` | ~6–7.5 months |
| **3 hours (default)** | **8** | **`16.6 mAh/day`** | **`12.2 mAh/day`** | **`28.8 mAh/day`** | **~7.5–9 months** |
| 4 hours | 6 | `12.5 mAh/day` | `12.2 mAh/day` | `24.7 mAh/day` | ~8–10 months |
| 6 hours | 4 | `8.3 mAh/day` | `12.2 mAh/day` | `20.5 mAh/day` | ~11–13 months |
| 12 hours | 2 | `4.2 mAh/day` | `12.2 mAh/day` | `16.4 mAh/day` | ~14–16 months |
