# AquaTrack Wiring Schematic

Electrical connections, 40-pin GPIO map, soldering notes, and pre-power-on checks for Raspberry Pi Zero 2 W, 2×20 `12 mm` stacking header, Witty Pi 4 L3V7 (`I2C 0x08`, `fw 0x37`), 3.7 V 10,000 mAh LiPo (JST-PH 2.0), HQ Camera V1.0 (`150 mm` CSI ribbon), and `WCMCU-2812B-16` 16-LED NeoPixel ring.

For mechanical assembly and wire routing inside the enclosure, see [hardware/README.md](README.md#assembly).

## System Wiring Diagram

```text
                ┌───────────────────────────────────────────────────────┐
                │            3.7V 10,000 mAh LiPo (1163115)             │
                │         [2-pin JST-PH 2.0 — VERIFY POLARITY]          │
                └──────────────────────────┬────────────────────────────┘
                                           │ Red (+) / Black (-)
                                           ▼ (JST-PH 2.0 Battery Socket — plug-in)
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                           UUGear Witty Pi 4 L3V7 (Top Board)                           │
│   USB-C (5V 1A charge)          Cuts 5V boost rail in deep sleep (~0.30 mA standby)    │
│                                                                                        │
│   40-Pin Stacking Header (with 12 mm pass-through extender onto Pi Zero 2 W)           │
│     • Pin 2 or 4 (5V switched)  ──────────────────────► Red   (24-26 AWG) ──┐          │
│     • Pin 6 or 9 (GND)          ──────────────────────► Black (24-26 AWG) ──┼──► To    │
│     • Pin 12     (GPIO 18/PWM0) ──[opt. 330-470 ohm]──► Data  (24-26 AWG) ──┘  LED Ring│
└──────────────────────────────────────────┬─────────────────────────────────────────────┘
                                           │ 40-pin GPIO Header
┌──────────────────────────────────────────▼─────────────────────────────────────────────┐
│                        Raspberry Pi Zero 2 W (Middle Board)                            │
│   Witty Pi uses: GPIO 2/3 (I2C), GPIO 4 (Btn), GPIO 5/6 (Chg), GPIO 14 (TXD), GPIO 17  │
│   CSI-2 Port (22-pin narrow, facing +X)                                                │
└──────────────────────────────────────────┬─────────────────────────────────────────────┘
                                           │ 150 mm Pi Zero CSI Ribbon (22-pin -> 15-pin)
                                           ▼
┌────────────────────────────────────────────────────────┐     ┌─────────────────────────┐
│        Raspberry Pi HQ Camera V1.0 (IMX477)            │     │  16-LED NeoPixel Ring   │
│        15-pin wide CSI connector (facing +X)           │     │   (WCMCU-2812B-16)      │
│        Tripod block detached; Arducam M12 lens         │     │  Solder pads at 3 o'clk:│
└────────────────────────────────────────────────────────┘     │   • 5V / VCC <- Red     │
                                                               │   • GND      <- Black   │
                                                               │   • DI / DIN <- Data    │
                                                               │   • DO / DOUT (NC/open) │
                                                               └─────────────────────────┘
```

> **Switched 5V rail requirement:** Connect NeoPixel `5V` to **Pin 2 or Pin 4** on the 40-pin header (downstream of Witty Pi's switched 5V boost converter) — never directly to the LiPo. This keeps NeoPixel standby draw at `0.00 mA` during deep sleep (avoiding ~384 mAh/day quiescent drain).

## 40-Pin Header Pinout

Looking down at Witty Pi 4 L3V7 / Pi Zero 2 W with **Pin 1 at top-left** (microSD on left, CSI on right):

```text
                       Odd (Inner)        Even (Outer)
                     ┌──────────────┬───┬───┬──────────────────────────┐
               free  │ 3V3          │ 1 │ 2 │ 5V  <- NeoPixel 5V (RED) │
     Witty Pi (I2C)  │ GPIO 2 (SDA) │ 3 │ 4 │ 5V  (alt NeoPixel 5V)    │
     Witty Pi (I2C)  │ GPIO 3 (SCL) │ 5 │ 6 │ GND <- NeoPixel GND (BLK)│
     Witty Pi (Btn)  │ GPIO 4       │ 7 │ 8 │ GPIO 14 (TXD) [Witty Pi] │
     (alt NeoPixel)  │ GND          │ 9 │10 │ GPIO 15 (RXD)            │
     Witty Pi (UP)   │ GPIO 17      │11 │12 │ GPIO 18 <- NeoPixel DI   │
                     │ GPIO 27      │13 │14 │ GND                      │
                     │  ...         │...│...│  ...                     │
     Witty Pi (Chg)  │ GPIO 5       │29 │30 │ GND                      │
     Witty Pi (Chg)  │ GPIO 6       │31 │32 │ GPIO 12                  │
                     └──────────────┴───┴───┴──────────────────────────┘
```

| NeoPixel Pad | Wire Color | Physical Pin | BCM / Function | Notes |
| :--- | :--- | :---: | :--- | :--- |
| `5V` / `VCC` | Red | **Pin 2** *(or 4)* | Switched `5V` | Cut to `0 V` by Witty Pi in deep sleep |
| `GND` | Black | **Pin 6** *(or 9 / 14)* | Ground | Common ground |
| `DI` / `DIN` | Yellow / Green | **Pin 12** | `GPIO 18` (`PWM0`) | Driven by `rpi_ws281x`; unused by Witty Pi 4 L3V7 |
| `DO` / `DOUT` | — | — | — | Leave unconnected |

All three connections sit on the outer even row (Pins 2, 6, 12), leaving `10.5 mm` of spare clearance for standard `14 mm` female DuPont plugs inside the 2-piece cover (`lid_base_frame` + `lid_pi_hood`).

![Open enclosure with the red, black, and data leads on header pins 2, 6, and 12, the LiPo plug on the right, and the CSI ribbon behind it](../docs/images/header-wiring.jpg)

*Left to right on the outer row: `5V` (Pin 2), `GND` (Pin 6), `DI` (Pin 12). The LiPo plugs in on the right, next to the CSI ribbon.*

## Soldering and Plug-In Connections

### 1. NeoPixel Ring (`WCMCU-2812B-16`) — 3 Solder Joints
- Use `3× 24–26 AWG` flexible silicone wires, **`18 cm`** long, terminated with female DuPont sockets on the header end.
- Solder the data wire to **`DI` / `DIN`** (not `DO` / `DOUT`), exiting cleanly from the rear or 3 o'clock edge so `diffuser_ring` snaps flat.
- Optional: place a `330–470 Ω` inline resistor on `DI` near the ring to damp ringing.
- `WS2812B-V5` rings normally accept Pi's `3.3 V` GPIO 18 directly over `< 25 cm`. If your ring flickers or shows wrong colors on `led.py --test`, add a `74AHCT125` level shifter or a `1N4001` diode in series with the ring's `5V` lead (drops `VCC` to `~4.3 V`, lowering logic-high threshold to `~3.0 V`).

### 2. Pi Zero 2 W 40-Pin Header *(Only if Bare Board)*
- Solder a 2×20 male pin header with long pins facing up (component side) and trim underside pins flush so nothing protrudes toward `pi_carrier_plate` above the LiPo.

### 3. LiPo JST-PH 2.0 Polarity Check (No Soldering)
1. Inspect the `+` and `-` silkscreen next to Witty Pi 4 L3V7's white 2-pin battery socket.
2. Orient the battery plug as it keys into the socket and verify **Red → `+`** and **Black → `-`**.
3. Confirm with a multimeter (`+3.7 V` to `+4.2 V` with red probe on Red, black on Black).
4. If reversed (common on third-party LiPo packs), lift one plastic retention tab with a needle, slide out the crimp, insulate it with tape while pulling the second crimp, and reinsert both swapped until they click.

### 4. HQ Camera CSI Ribbon Orientation (No Soldering)
- **Pi Zero 2 W (22-pin narrow)**: Contacts facing **down** toward the Pi PCB (blue stiffener up).
- **HQ Camera (15-pin wide)**: Contacts facing the camera PCB (blue stiffener away from PCB toward the black latch).
- Route with a smooth U-bend through the `+X` chute; do not crease the flex cable.

## Pre-Sealing Smoke Tests

Before snapping on the 2-piece cover (`lid_base_frame` + `lid_pi_hood`), run these checks on the bench with `touch /tmp/aquatrack_maintenance` active:

1. **Continuity check (power off, LiPo unplugged)**: Confirm `> 1 kΩ` between Pin 2 (`5V`) and Pin 6 (`GND`).
2. **Witty Pi I2C detection**:
   ```bash
   sudo i2cdetect -y 1   # expect address 08
   ```
3. **NeoPixel ring test** (6 anti-glare LEDs `[1, 2, 3, 12, 13, 14]` flash warm white for 2.5 s):
   ```bash
   sudo ~/aqua_track/water_meter_reader/aqua_env/bin/python ~/aqua_track/water_meter_reader/led.py --test
   ```
4. **Full hardware + backend self-test**:
   ```bash
   sudo ~/aqua_track/water_meter_reader/aqua_env/bin/python ~/aqua_track/water_meter_reader/capture_and_push.py \
     --backend-url http://<DOCKER_HOST_IP>:8080/api/meter/ingest \
     --self-test
   ```
   Confirm `ALL CHECKS PASSED` (`fw=0x37`, valid voltage/temperature, `ALARM1_armed=True`, `NeoPixel ring: OK`, `Camera driver: OK`, `Backend /health: OK`).
