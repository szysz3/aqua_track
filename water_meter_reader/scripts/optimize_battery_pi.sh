#!/usr/bin/env bash
# Optimizes Raspberry Pi Zero 2 W for maximum battery life WITH Witty Pi 4 L3V7
# and GPIO 18 WS2812B (rpi_ws281x) compatibility.
set -euo pipefail

echo "=== Optimizing Raspberry Pi Zero 2 W for Witty Pi 4 L3V7 Battery Operation ==="

# 1. Disable unneeded background services to cut boot time and active current.
#    NOTE: We intentionally do NOT disable wittypi.service or avahi-daemon (unless static IP is used).
SERVICES_TO_DISABLE=(
  bluetooth.service
  hciuart.service
  triggerhappy.service
  ModemManager.service
  cups.service
)

UNIT_FILES="$(systemctl list-unit-files --no-pager 2>/dev/null || true)"
for svc in "${SERVICES_TO_DISABLE[@]}"; do
  if grep -Eq "^${svc}([[:space:]]|$)" <<< "${UNIT_FILES}"; then
    sudo systemctl disable --now "${svc}" || true
    echo "Disabled ${svc}"
  fi
done

# 2. Disable Linux serial login console while keeping hardware UART enabled so
#    getty never interferes with Witty Pi 4 L3V7's GPIO 14 (TXD) shutdown detect.
if command -v raspi-config >/dev/null 2>&1; then
  sudo raspi-config nonint do_serial_cons 1 || true
  sudo raspi-config nonint do_i2c 0 || true
  echo "Configured I2C enabled + serial login console disabled"
fi

# 3. Configure boot overlays under an explicit `[all]` section so prior `[cm4]`/`[pi4]`/`[pi5]`
#    filters in Raspberry Pi OS Bookworm/Trixie config.txt can never swallow these lines:
#    - `enable_uart=1` + `dtoverlay=disable-bt`: GPIO 14 (TXD) goes HIGH on boot and drops
#      LOW on halt so Witty Pi 4 L3V7 cuts the 5V boost converter cleanly.
#    - `dtparam=audio=off`: REQUIRED so snd_bcm2835 does not claim PWM0 on GPIO 18
#      (which would conflict with `rpi_ws281x` driving the 16-LED NeoPixel ring).
#    - `camera_auto_detect=1`: Auto-detects the IMX477 Raspberry Pi HQ Camera.
#    - `dtparam=act_led_trigger=none` + `dtparam=act_led_activelow=on`: keeps Pi Zero 2 W's
#      active-low green ACT LED off instead of stuck on.
BOOT_CFG="/boot/firmware/config.txt"
if [ ! -f "${BOOT_CFG}" ]; then
  BOOT_CFG="/boot/config.txt"
fi

if [ -f "${BOOT_CFG}" ] && ! grep -q "aquatrack-battery-tuning" "${BOOT_CFG}"; then
  cat << 'EOF' | sudo tee -a "${BOOT_CFG}"

[all]
# --- aquatrack-battery-tuning ---
enable_uart=1
dtoverlay=disable-bt
dtparam=i2c_arm=on
dtparam=audio=off
camera_auto_detect=1
dtparam=act_led_trigger=none
dtparam=act_led_activelow=on
EOF
  echo "Appended Witty Pi 4 L3V7 + GPIO 18 PWM + low-power overlays to ${BOOT_CFG}"
fi

echo "Optimization complete! Reboot once after installing Witty Pi software."
