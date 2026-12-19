# Water Meter Reader — Raspberry Pi Zero 2 W + HQ Camera + Witty Pi 4 L3V7

Production one-shot battery edge client for **Raspberry Pi Zero 2 W + Raspberry Pi HQ Camera (Arducam M12 Lens) + 16-LED NeoPixel Ring (`WCMCU-2812B-16`) + UUGear Witty Pi 4 L3V7 + 3.7 V 10,000 mAh LiPo**.

See also the root [README.md](../README.md) and wiring diagram in [hardware/WIRING.md](../hardware/WIRING.md).

---

## Architecture & Production Safeguards

1. **Ultra-Low Standby (`~0.30 mA`)**: Between readings, Witty Pi 4 L3V7 cuts the 5V `MP3423` boost rail completely (`0.00 mA` NeoPixel quiescent draw). [scripts/setup_wittypi.sh](scripts/setup_wittypi.sh) disables Witty Pi's white standby LED blink (`REG 20 = 0`), disables dummy load (`REG 23 = 0`), sets pulse interval to `20 s` (`REG 18 = 20`), sets a `3.2 V` LiPo low-voltage cutoff (`REG 19 = 32`), and on Witty Pi 4 L3V7 (`fw_id == 0x37`) sets `REG 22 = 0` so plugging in a USB-C power bank in the garage charges quietly without unwanted boots.
2. **Direct `rpi_ws281x` NeoPixel Ring Driver**:
   - [led.py](led.py) drives GPIO 18 (`PWM0`, DMA channel 10, `WS2811_STRIP_GRB`) directly via `rpi-ws281x`.
   - **Two hard OS requirements for GPIO 18 WS2812B**:
     1. Run as **`root`** (`sudo` / systemd `User=root`) for `/dev/mem` PWM/DMA access.
     2. Disable onboard audio (**`dtparam=audio=off`** in `/boot/firmware/config.txt`, applied automatically by [scripts/optimize_battery_pi.sh](scripts/optimize_battery_pi.sh)) so `snd_bcm2835` never conflicts with PWM0 on GPIO 18.
3. **Dark-Garage Adaptive Capture & White Balance**: On RTC wake, [capture_and_push.py](capture_and_push.py) lights an **asymmetric 6-LED warm-white subset** (`[1, 2, 3, 12, 13, 14]` at `22%`) *before* starting the HQ Camera ISP, locks centre-weighted AE (`EV = -0.4`) and `awb_mode = "indoor"` (or optional fixed `colour_gains` in `edge_config.json`) over `0.65 s` to stabilize IMX477 color under narrow-band warm WS2812B LEDs, checks central dial luminance in memory, and automatically takes 1 corrective bracketed shot if clipped or underexposed.
4. **Full I2C Telemetry, Remote Config Sync & Dynamic Path Discovery**: [battery_telemetry.py](battery_telemetry.py) reads Witty Pi 4 L3V7 (`0x08`, `fw 0x37`) input voltage, load-compensated 1S LiPo `%`, power mode (`battery` vs `usb_5v`), and onboard `LM75B` garage pipe temperature (`°C`), validating `ALARM1` against Witty Pi's RTC clock (including month rollovers and stale previous-day rejection). Uploads reuse one `X-Capture-Id` idempotency header across retries (no retry on `4xx`) and atomically sync remote `edge_config` (`active_led_indices`, `led_brightness`, `led_color_rgb`, `exposure_ev`, and `wake_interval_minutes` → `schedule.wpi` ground truth while preserving custom schedules). Both `capture_and_push.py` and `setup_wittypi.sh` auto-detect `/home/<user>/wittypi` regardless of Pi username.
5. **Triple-Layer Anti-Drain Shutdown Protection**:
   - Normal completion waits for Witty Pi boot scripts (`syncTime.sh`, `beforeScript.sh`, `runScript.sh`) to finish AND verifies a **future** `ALARM1` is armed over I2C (self-healing via `runScript.sh` if unset or stale), then runs `sudo shutdown -h now` (`GPIO 14 / TXD` goes LOW → Witty Pi cuts 5V).
   - Python `SIGALRM` hard `85 s` watchdog raises a `BaseException`-derived `WatchdogTimeoutError` (never swallowed by `except Exception`/`OSError`) so LEDs turn off and `safe_shutdown()` runs safely outside signal context if camera or network hangs.
   - `systemd` `TimeoutStartSec=120` + `ExecStopPost` (which runs `capture_and_push.py --ensure-alarm` with a shell fallback waiting for `syncTime.sh`/`runScript.sh` + self-healing `ALARM1` before halting) guarantees clean poweroff without stranding the Pi offline, unless a maintenance flag file exists. Secrets (`AQUATRACK_API_KEY`) are stored in `/etc/aquatrack/env` (`0600`, `root:root`).

> **⚠️ Hardware Polarity Check Before First Plug-In**: Verify the red (`+`) and black (`-`) wires on your `3.7 V 10,000 mAh` LiPo JST-PH 2.0 plug match the **`+` silkscreen** printed next to the battery socket on Witty Pi 4 L3V7! Many third-party LiPo packs have reversed JST-PH 2.0 pins—lift the plastic locking tabs with a needle and swap the two crimp pins before plugging in.

### GPIO Wiring (Zero Conflict with Witty Pi 4 L3V7)
- **Witty Pi 4 L3V7 uses**: `GPIO 2/3` (I2C `0x08`), `GPIO 4` (Switch), `GPIO 5/6` (Charger status), `GPIO 14 / TXD` (Shutdown detect), `GPIO 17` (`SYS_UP`).
- **16-LED NeoPixel Ring (`WCMCU-2812B-16`) connects to**: `5V` (Pin 2 or 4 — switched rail), `GND` (Pin 6 or 9), and **`GPIO 18` (Physical Pin 12)** — completely unused by Witty Pi 4 L3V7.

---

## 1-Click Setup & Hardware Verification (Recommended)

### Option A: One Command from Your Mac / Docker Host (Over SSH)
[scripts/deploy_to_rpi.sh](scripts/deploy_to_rpi.sh) auto-detects your host LAN IP and `backend/.env` port/auth, syncs `water_meter_reader/` to a fresh Raspberry Pi OS Lite image (no `git` or `rsync` needed on the Pi), runs full provisioning, automatically reboots & waits for SSH if boot overlays changed, and executes Witty Pi + NeoPixel + HQ Camera + backend `--self-test`:

```bash
./water_meter_reader/scripts/deploy_to_rpi.sh <pi_user>@<pi_host>

# Optional flags:
#   --backend-url http://<DOCKER_HOST_IP>:8080  Use when Docker backend is not on this machine
#   --api-key <token>  Override AQUATRACK_API_KEY (transferred via 0600 temp file, never CLI argv)
#   --preview          Launch live M12 lens focus preview after self-test passes
#   --test-ocr         Also run 1 live capture + Hybrid CV/LLM OCR push (--no-shutdown)
#   --enable-service   Install & enable aquatrack-oneshot.service (keeps maintenance mode on)
#   --sync-only        Only sync water_meter_reader/ code to the Pi and exit
#   --allow-no-wittypi Bench test without Witty Pi 4 L3V7 HAT attached
#   --remote-dir <p>   Target repo directory on the Pi (default: ~/aqua_track)
#   --ssh-port <port>  Custom SSH port | --ssh-key <path> SSH private key | --no-reboot-wait
```

### Option B: One Command Directly on the Raspberry Pi
Run [scripts/setup_rpi.sh](scripts/setup_rpi.sh) on the Pi (idempotent — if boot overlays require a reboot, re-run `./scripts/setup_rpi.sh` after rebooting with no extra flags; pass `--skip-wittypi-install` if you prefer installing UUGear's Witty Pi 4 software manually after inspecting it):

```bash
cd ~/aqua_track/water_meter_reader
./scripts/setup_rpi.sh --backend-url http://<DOCKER_HOST_IP>:8080
```

---

## Manual Step-by-Step Setup on Raspberry Pi Zero 2 W

```bash
# 0. Prevent auto-shutdown while setting up
touch /tmp/aquatrack_maintenance

# 1. Install OS packages (includes build headers in case rpi-ws281x builds from source)
sudo apt update
sudo apt install -y \
  python3-picamera2 python3-venv python3-dev build-essential \
  python3-smbus2 python3-pil i2c-tools git
sudo raspi-config nonint do_i2c 0

# 2. Install UUGear Witty Pi 4 software into ~/wittypi (if not yet installed)
cd ~
wget https://www.uugear.com/repo/WittyPi4/install.sh
sudo sh install.sh

# 3. Create AquaTrack virtualenv (--system-site-packages exposes apt python3-picamera2)
cd ~/aqua_track/water_meter_reader
python3 -m venv aqua_env --system-site-packages
source aqua_env/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
deactivate

# 4. Apply low-power + UART TXD + audio=off boot overlays, then reboot once
chmod +x led.py capture_and_push.py scripts/*.sh
./scripts/optimize_battery_pi.sh
sudo reboot
```

After rebooting (create `/boot/firmware/aquatrack_maintenance` before rebooting if `aquatrack-oneshot.service` is already enabled — see [Entering & Exiting Maintenance Mode](#entering--exiting-maintenance-mode)):

```bash
touch /tmp/aquatrack_maintenance
cd ~/aqua_track/water_meter_reader

# 5. Program Witty Pi 4 L3V7 registers (LED blink off, dummy load off, 3.2V cutoff) & 3h schedule.wpi
sudo ./scripts/setup_wittypi.sh
```

---

## Bench Verification, CLI Reference & M12 Lens Focusing

### `capture_and_push.py` CLI Flags
| Flag | Description |
| :--- | :--- |
| `--backend-url <url>` | Override Docker backend `/api/meter/ingest` URL (also saved to `edge_config.json` unless `--self-test`) |
| `--api-key <token>` | Optional `AQUATRACK_API_KEY` header secret (explicit CLI value is saved to `edge_config.json` with `0600`; env-supplied keys from `/etc/aquatrack/env` are never written to `edge_config.json`) |
| `--self-test` | Non-destructive check of Witty Pi I2C (`fw=0x37`, voltage, temp, `ALARM1`), NeoPixel ring, camera driver, and backend `/health` |
| `--allow-no-wittypi` | Allow `--self-test` to pass without Witty Pi HAT attached (bench testing) |
| `--preview-loop` | Continuously stream `skip_ocr=true` frames every 3 s to `/setup` for M12 lens focusing |
| `--no-shutdown` | Run 1 full capture + Hybrid OCR push without halting afterward |
| `--configure-wittypi` | Write low-power I2C registers to Witty Pi 4 L3V7 and exit |
| `--ensure-alarm` | Wait for Witty Pi boot scripts and verify/self-heal a future `ALARM1` over I2C, then exit |

### Common Bench Commands
```bash
# 1. Test the 16-LED NeoPixel Ring directly (2.5s warm-white flash on 6 anti-glare LEDs)
sudo ~/aqua_track/water_meter_reader/aqua_env/bin/python led.py --test

# 2. Full non-destructive hardware & backend self-test
sudo ~/aqua_track/water_meter_reader/aqua_env/bin/python capture_and_push.py \
  --backend-url http://<DOCKER_HOST_IP>:8080/api/meter/ingest \
  --self-test

# 3. Focus Arducam M12 lens live in http://<DOCKER_HOST_IP>:8080/setup (refreshes every 3s)
sudo ~/aqua_track/water_meter_reader/aqua_env/bin/python capture_and_push.py \
  --backend-url http://<DOCKER_HOST_IP>:8080/api/meter/ingest \
  --preview-loop

# 4. Run 1 full end-to-end Hybrid OCR & telemetry push (no shutdown)
sudo ~/aqua_track/water_meter_reader/aqua_env/bin/python capture_and_push.py \
  --backend-url http://<DOCKER_HOST_IP>:8080/api/meter/ingest \
  --no-shutdown
```
Check `http://<DOCKER_HOST_IP>:8080/setup` to confirm the upright `1024×1024` processed photo and Hybrid CV + `gpt-6.1-terra` reading (1 L precision) match your meter dial.

---

## Production Battery Go-Live Checklist (Switching Off USB-5V Bench Mode)

1. **Charge LiPo to 100%** via Witty Pi’s USB-C port (wait for green/`FULL` LED), then **unplug USB-C**.
2. **Sync code, verify hardware on battery, and enable `aquatrack-oneshot.service`**:
   - From Mac/Docker host:
     ```bash
     ./water_meter_reader/scripts/deploy_to_rpi.sh <pi_user>@<pi_host> \
       --backend-url http://<DOCKER_HOST_IP>:8080 \
       --enable-service
     ```
   - Or directly on the Pi:
     ```bash
     cd ~/aqua_track/water_meter_reader
     sudo ./scripts/setup_wittypi.sh
     sudo ./aqua_env/bin/python capture_and_push.py --self-test
     sudo ./scripts/install_service.sh --backend-url http://<DOCKER_HOST_IP>:8080/api/meter/ingest
     ```
   Confirm `--self-test` prints `fw=0x37`, **`mode=battery`**, valid LiPo `V` & `%`, and **`ALARM1_armed=True`**.
3. **Remove all maintenance flags and power off cleanly**:
   ```bash
   sudo rm -f /tmp/aquatrack_maintenance /boot/firmware/aquatrack_maintenance /boot/aquatrack_maintenance
   sudo shutdown -h now
   ```
4. **Verify autonomous cycle**:
   - ~15–20 s after `shutdown -h now`, **all LEDs on Pi & Witty Pi must go dark** (Witty Pi cut the 5V rail).
   - On the next RTC wake, confirm Home Assistant shows `sensor.aquatrack_power_mode = battery`, a live `sensor.aquatrack_battery_level` (`%`), and an updated meter reading — followed by clean halt ~30–40 s later.

---

## Entering & Exiting Maintenance Mode

When `aquatrack-oneshot.service` is enabled on a production Pi, **`capture_and_push.py` evaluates maintenance flags once at startup** and then calls `sudo shutdown -h now` after the capture finishes (~25–30 s). Because of that, **creating `/tmp/aquatrack_maintenance` over SSH after boot can race startup and fail to stop shutdown** — removing the microSD card and placing the flag on the boot partition is the **preferred, reliable procedure**.

### Entering Maintenance Mode (Preferred: microSD Card)

1. Confirm the Pi is halted (**all LEDs on Pi & Witty Pi dark**). Unplug USB-C from Witty Pi before pulling the card.
2. Insert the microSD card into your computer and locate the boot partition (usually `bootfs` on macOS, mounted at `/boot/firmware` on Raspberry Pi OS Bookworm/Trixie or `/boot` on older releases).
3. Create an empty file named `aquatrack_maintenance` (no file extension) at the root of the boot partition and eject safely:
   - **macOS:**
     ```bash
     ls /Volumes
     touch /Volumes/bootfs/aquatrack_maintenance
     diskutil eject /Volumes/bootfs
     ```
     *(Replace `bootfs` if your volume has a different name.)*
   - **Linux / Windows:** Create an empty `aquatrack_maintenance` file at the top level of `bootfs` and safely eject.
4. Reinsert the microSD card into the Pi Zero 2 W.
5. **Power on via Witty Pi 4 L3V7** *(do not plug USB power directly into the Pi Zero 2 W while Witty Pi is attached)*:
   - Because `REG 22 = 0` disables USB-C auto-boot, plugging USB-C into Witty Pi only charges the battery. Give the **Witty Pi push button a short tap** to wake the Pi.
   - If the Witty Pi button does not wake the Pi (MCU latched or weak USB-C supply), unplug **both USB-C and the LiPo JST-PH 2.0 connector** for ~30 s, reconnect (LiPo and/or a 5V/2A+ USB-C PSU into Witty Pi), and tap the button again. *(Witty Pi 4 L3V7 has no coin cell, so disconnecting both clears the RTC until `daemon.sh` / `syncTime.sh` re-syncs it on boot.)*
6. SSH into the Pi normally — `/boot/firmware/aquatrack_maintenance` persists across reboots, so both `capture_and_push.py` and systemd `ExecStopPost` stay idle until you remove it.

> **Why `/tmp/aquatrack_maintenance` is secondary:** It is only safe for bench runs where `aquatrack-oneshot.service` is not running yet (or inside a boot already held open by `/boot/firmware/aquatrack_maintenance`, which is how `setup_rpi.sh` uses it). It is wiped on reboot and is **not** guaranteed to stop an already-started `capture_and_push.py` run.

### Exiting Maintenance Mode (Returning to Autonomous Battery Sleep)

1. If the LiPo was unplugged during maintenance/reset, run `sudo shutdown -h now` (leave the boot flag in place), wait for all LEDs to go dark, reconnect the LiPo, unplug USB-C, and tap the Witty Pi button to boot once on battery.
2. Confirm `--self-test` prints `fw=0x37`, **`mode=battery`**, valid LiPo `V` & `%`, and **`ALARM1_armed=True`**.
3. Remove **all** maintenance flags and power off cleanly:
   ```bash
   sudo rm -f /tmp/aquatrack_maintenance /boot/firmware/aquatrack_maintenance /boot/aquatrack_maintenance
   sudo shutdown -h now
   ```
4. Confirm all LEDs on the Pi & Witty Pi turn completely dark ~15–20 s later.

---

## Troubleshooting

| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| `NeoPixel unavailable (rpi_ws281x: ...)` | Not running as root, missing `rpi-ws281x`, or onboard audio claiming PWM0 | Run with `sudo`, confirm `dtparam=audio=off` in `/boot/firmware/config.txt` + reboot, test with `sudo aqua_env/bin/python led.py --test`. |
| `Witty Pi I2C: source=none` | I2C disabled or HAT not seated | Run `sudo i2cdetect -y 1` (should show `0x08`). Re-run `sudo raspi-config nonint do_i2c 0`. |
| Pi shuts down but Witty Pi keeps 5V rail on | `enable_uart=1` missing or serial console holding `TXD` | Re-run `./scripts/optimize_battery_pi.sh` and reboot; verify `enable_uart=1` and `dtoverlay=disable-bt` are in `/boot/firmware/config.txt`. |
| Pi does not wake up after 3 hours | `ALARM1` was not armed before shutdown, or Witty Pi `daemon.sh` failed at boot | Run `sudo ./scripts/setup_wittypi.sh`, check `sudo systemctl status wittypi` (ensure `/etc/init.d/wittypi` points to `~/wittypi/daemon.sh`, not `/tmp/wittypi`), and verify `RTC` (`OS_flag=False`, valid year) + `ALARM1_armed=True` via `--self-test`. *(Note: after a mid-cycle manual boot, `runScript.sh` skips the rest of the current `OFF` window and wakes at the following cycle boundary.)* |
| `Witty Pi RTC: ... (OS_flag=True, valid=False)` | Backup power lost (LiPo + USB-C both removed) or `syncTime.sh` never ran on boot | Ensure `wittypi` daemon is running (`sudo systemctl status wittypi`), run `sudo ~/wittypi/syncTime.sh` (with NTP synced), then re-run `sudo ./scripts/setup_wittypi.sh`. |
| Backend unreachable on boot | Slow Wi-Fi association or wrong IP/port | Confirm static IP & `AQUATRACK_PORT` on Docker host; inspect logs with `sudo journalctl -u aquatrack-oneshot.service -b -1`. |

---

## Battery Runtime & Power Budget

Physics-based runtime model for **Raspberry Pi Zero 2 W + HQ Camera + 6-LED NeoPixel subset + Witty Pi 4 L3V7 + 3.7 V 10,000 mAh LiPo** with [scripts/optimize_battery_pi.sh](scripts/optimize_battery_pi.sh) and [scripts/setup_wittypi.sh](scripts/setup_wittypi.sh) applied:

### Per-Wake Energy Profile
| Cycle Phase | Duration | Active Components | Current @ 5.0 V | Charge @ 5.0 V |
| :--- | :---: | :--- | :---: | :---: |
| 1. Boot & Wi-Fi DHCP | `12.0 s` | Pi Zero 2 W CPU + Wi-Fi | `210 mA` | `2,520 mA·s` |
| 2. 6-LED AE Lock & Capture | `2.6 s` | Pi Zero 2 W + IMX477 + 6 NeoPixels @ 22% | `312 mA` avg | `810 mA·s` |
| 3. HTTP POST + OCR Response | `3.5 s` | Pi Zero 2 W Wi-Fi TX (~350 KB JPEG) | `230 mA` | `805 mA·s` |
| 4. Clean Shutdown (`TXD` LOW) | `4.4 s` | Unmount FS & Witty Pi 5V rail cut | `160 mA` | `704 mA·s` |
| **Total per Cycle** | **`22.5 s`** | | **Avg `215 mA`** | **`1.34 mAh` @ 5 V (`2.08 mAh` @ 3.7 V, `η ≈ 87%`)** |

### Standby, Derating & Expected Runtime (`8,500 mAh` Usable at `5–15 °C`)
- **Deep standby**: `~0.30 mA` (`7.20 mAh/day`) with Witty Pi LED blink & dummy load off (`0.00 mA` NeoPixel draw while 5V rail is cut), plus `~1.5%/month` LiPo self-discharge (`~5.0 mAh/day`) = **`12.2 mAh/day`** baseline.
- **Usable capacity**: `85%` of `10,000 mAh` (`8,500 mAh`) accounting for cool garage temperatures and `3.2 V` cutoff (`REG 19 = 32`).

| Wake Schedule | Readings / Day | Active Draw | Standby + Self-Discharge | Total Daily Draw | Ideal / Field-Adjusted Runtime* |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Every 1 hour** | 24 | `49.9 mAh/day` | `12.2 mAh/day` | `62.1 mAh/day` | ~4.5 mo / **~3.5–4.5 months** |
| **Every 2 hours** | 12 | `25.0 mAh/day` | `12.2 mAh/day` | `37.2 mAh/day` | ~7.5 mo / **~6–7.5 months** |
| **Every 3 hours (Default)** | 8 | `16.6 mAh/day` | `12.2 mAh/day` | `28.8 mAh/day` | ~9.7 mo / **~7.5–9 months** |
| **Every 4 hours** | 6 | `12.5 mAh/day` | `12.2 mAh/day` | `24.7 mAh/day` | ~11.3 mo / **~8–10 months** |
| **Every 6 hours** | 4 | `8.3 mAh/day` | `12.2 mAh/day` | `20.5 mAh/day` | ~13.6 mo / **~11–13 months** |
| **Twice Daily** | 2 | `4.2 mAh/day` | `12.2 mAh/day` | `16.4 mAh/day` | ~17.0 mo / **~14–16 months** |

*\*Field-adjusted range accounts for real-world `25–35 s` cold-boot + `NetworkManager` + `picamera2` import times on Raspberry Pi OS Bookworm/Trixie.*
