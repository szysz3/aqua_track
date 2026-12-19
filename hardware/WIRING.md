# AquaTrack V2.3 — Wiring & Soldering Schematic

Complete electrical schematic, 40-pin GPIO map, solderless DuPont extender guide, and pre-power-on smoke-check for:
- **Raspberry Pi Zero 2 W**
- **2×20 Extra-Long Gold-Pin Stacking Extender** (`2.54 mm` pitch, `12 mm` male pins — passes through Witty Pi so GPIO pins are accessible without soldering onto Witty Pi)
- **UUGear Witty Pi 4 L3V7** (`I2C 0x08`, `fw_id 0x37`)
- **3.7V 10,000 mAh LiPo (`1163115`, JST-PH 2.0)**
- **Raspberry Pi HQ Camera V1.0 (IMX477) + 150 mm Pi Zero CSI Ribbon**
- **16-LED WS2812B NeoPixel Ring (`WCMCU-2812B-16`, 68 mm OD)**

---

## 1. Complete System Wiring Diagram

```text
                ┌───────────────────────────────────────────────────────┐
                │            3.7V 10,000 mAh LiPo (1163115)             │
                │         [2-pin JST-PH 2.0 — VERIFY POLARITY!]         │
                └──────────────────────────┬────────────────────────────┘
                                           │ Red (+) / Black (-)
                                           ▼ (JST-PH 2.0 Battery Socket — NO SOLDERING)
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                           UUGear Witty Pi 4 L3V7 (Top Board)                           │
│   USB-C (5V 1A charge only)     Switches 5V rail OFF in deep sleep (~0.30 mA standby)  │
│                                                                                        │
│   40-Pin Stacking Header (seated directly onto Raspberry Pi Zero 2 W 40-pin header)    │
│     • Pin 2 or 4 (5V switched)  ──────────────────────► Red   (24-26 AWG) ──┐          │
│     • Pin 6 or 9 (GND)          ──────────────────────► Black (24-26 AWG) ──┼──► To    │
│     • Pin 12     (GPIO 18/PWM0) ──[opt. 330–470 Ω]────► Data  (24-26 AWG) ──┘  LED Ring│
└──────────────────────────────────────────┬─────────────────────────────────────────────┘
                                           │ 40-pin GPIO Header (seated together)
┌──────────────────────────────────────────▼─────────────────────────────────────────────┐
│                        Raspberry Pi Zero 2 W (Middle Board)                            │
│   Uses: GPIO 2/3 (I2C), GPIO 4 (Switch), GPIO 5/6 (Charge), GPIO 14 (TXD), GPIO 17     │
│   CSI-2 Port (22-pin narrow, facing +X)                                                │
└──────────────────────────────────────────┬─────────────────────────────────────────────┘
                                           │ 150 mm Pi Zero CSI Ribbon (22-pin → 15-pin)
                                           │ Gentle U-bend through +X chute (NO SOLDERING)
                                           ▼
┌────────────────────────────────────────────────────────┐     ┌─────────────────────────┐
│        Raspberry Pi HQ Camera V1.0 (IMX477)            │     │  16-LED NeoPixel Ring   │
│        15-pin wide CSI connector (facing +X)           │     │   (WCMCU-2812B-16)      │
│        Tripod block detached; Arducam M12 lens         │     │  Solder pads at 3 o'clk:│
└────────────────────────────────────────────────────────┘     │   • 5V / VCC ◄── Red    │
                                                               │   • GND      ◄── Black  │
                                                               │   • DI / DIN ◄── Data   │
                                                               │   • DO / DOUT (NC/open) │
                                                               └─────────────────────────┘
```

> **CRITICAL POWER RULE**: Connect the NeoPixel ring's **`5V`** wire to **Pin 2 or Pin 4** on the 40-pin header (downstream of Witty Pi 4 L3V7's switched `MP3423` boost rail) — **NEVER** directly to the LiPo battery! That guarantees **`0.00 mA`** NeoPixel quiescent draw during deep sleep (saving ~384 mAh/day).

---

## 2. 40-Pin Header Pinout (Witty Pi 4 L3V7 + NeoPixel Ring)

Orientation: looking down at the top of the Witty Pi 4 L3V7 / Pi Zero 2 W with **Pin 1 at top-left** (microSD card on the left, CSI port on the right).

```text
                       Odd (Inner)        Even (Outer)
                     ┌──────────────┬───┬───┬──────────────────────────┐
               free  │ 3V3          │ 1 │ 2 │ 5V  ◄── NeoPixel 5V (RED)│
     Witty Pi (I2C)  │ GPIO 2 (SDA) │ 3 │ 4 │ 5V  (alt NeoPixel 5V)    │
     Witty Pi (I2C)  │ GPIO 3 (SCL) │ 5 │ 6 │ GND ◄── NeoPixel GND(BLK)│
     Witty Pi (Btn)  │ GPIO 4       │ 7 │ 8 │ GPIO 14 (TXD) [Witty Pi] │
     (alt NeoPixel)  │ GND          │ 9 │10 │ GPIO 15 (RXD)            │
     Witty Pi (UP)   │ GPIO 17      │11 │12 │ GPIO 18 ◄── NeoPixel DI  │
                     │ GPIO 27      │13 │14 │ GND                      │
                     │  ...         │...│...│  ...                     │
     Witty Pi (Chg)  │ GPIO 5       │29 │30 │ GND                      │
     Witty Pi (Chg)  │ GPIO 6       │31 │32 │ GPIO 12                  │
                     │  ...         │33 │34 │  ...                     │
                     └──────────────┴───┴───┴──────────────────────────┘
```

### Exact 3-Wire Connection Table (`WCMCU-2812B-16` → 40-Pin Header)

| NeoPixel Ring Pad | Wire Color | Physical Pin | BCM / Function | Notes |
| :--- | :--- | :---: | :--- | :--- |
| **`5V`** (or `VCC`) | Red | **Pin 2** *(or Pin 4)* | Switched `5V` rail | Cut to `0V` by Witty Pi in standby (`0.00 mA` sleep draw) |
| **`GND`** | Black | **Pin 6** *(or Pin 9 / 14)* | Ground | Common ground with Pi & Witty Pi |
| **`DI`** (or `DIN`) | Yellow / Green | **Pin 12** | **`GPIO 18` (`PWM0`)** | Driven directly by `rpi_ws281x`; unused by Witty Pi 4 L3V7 |
| **`DO`** (or `DOUT`) | *(none)* | — | — | **Leave unconnected!** (Data Out for chaining a 2nd ring) |

> **Notice**: Pins **2 (`5V`)**, **6 (`GND`)**, and **12 (`GPIO 18`)** are all on the **even (outer) row** next to each other, making jumper wiring or soldering clean and low-profile inside the `electronics_lid`.

---

## 3. What Actually Needs Soldering

Only **1 component requires soldering** (2 if your Pi Zero 2 W came without a header):

### A. 16-LED NeoPixel Ring (`WCMCU-2812B-16`) — 3 Solder Joints
1. **Wire choice:** Use **3× `24–26 AWG` flexible silicone stranded wires**, **`18 cm`** long (gives slack to route cleanly through `shroud_tube`'s 3 o'clock `6 × 14 mm` slot and up the `+X` cable chute to the Witty Pi top header without straining the pads).
2. **Double-check `DI` vs `DO`:** Solder the signal wire to **`DI` / `DIN`** (Data **In**), NOT `DO` / `DOUT`. If you accidentally solder to `DO`, the LEDs will never light up.
3. **Solder from the rear side of the ring (if pads are double-sided)** or flat along the 3 o'clock edge so wires exit straight back through `shroud_tube`'s `6 × 14 mm` wire slot without hitting the snap-in `diffuser_ring`.
4. **Optional protection resistor (good practice):** Splice a **`330 Ω` to `470 Ω` (1/4 W)** resistor inline on the `DI` wire (covered with heat-shrink tubing) near the ring to damp ringing and protect the first WS2812B chip. Short 15–20 cm leads also work directly without it, though the resistor is recommended if you have one handy.
5. **Header end — Solderless Female DuPont Plugs onto the `12 mm` Extender Pins (V2.3 Edge-On Carrier):** With the `12 mm` gold-pin stacking extender passing through Witty Pi 4 L3V7, the V2.3 edge-on vertical `pi_carrier_plate` provides **`55.5 mm` of clear depth along `Y`** (`-22.75 .. +32.75 mm` inside the rim, `+35.3 mm` inside the lid) — accommodating the full **`30.0 mm`** board+extender+pin stack and **`45.0 mm`** plugged-in standard `14 mm` female DuPont jumper connectors + bent wires with **`+10.5 mm` of spare margin**! Simply plug the 3 female DuPont ends straight onto the exposed male pins **2 (`5V`)**, **6 (`GND`)**, and **12 (`GPIO 18`)** (no soldering onto Witty Pi required!).

> **3.3 V Logic Level Note**: Modern `WS2812B-V5` rings (including standard `WCMCU-2812B-16` boards) reliably accept Pi Zero 2 W's `3.3 V` GPIO 18 signal directly over `< 25 cm` wire. If your specific ring ever flickers or displays wrong colors on `led.py --test`, add either a `74AHCT125` level shifter or a `1N4001` diode in series with the ring's `5V` wire (drops ring `VCC` to `~4.3 V`, lowering its logic-high threshold from `3.5 V` to `3.0 V`).

### B. Raspberry Pi Zero 2 W 40-Pin Header *(Only if Not Pre-Soldered)*
- If you bought a bare Pi Zero 2 W (not the **WH** pre-soldered version), solder a standard **2×20 male pin header** with the long pins pointing **UP** (component side of the Pi), so Witty Pi 4 L3V7's female stacking header plugs cleanly straight down onto it.
- Keep solder joints on the **underside** of the Pi Zero 2 W trimmed short and clean — `pi_carrier_plate` sits directly above the 10,000 mAh LiPo pouch (`1 mm` felt/foam pad recommended under `pi_carrier_plate`).

### C. Plug-and-Play Connections *(Zero Soldering)*
1. **3.7V 10,000 mAh LiPo (`JST-PH 2.0`) → Witty Pi 4 L3V7 White Battery Socket:**
   - **⚠️ MANDATORY POLARITY CHECK BEFORE PLUGGING IN:**
     1. Look at the **`+` and `-` silkscreen** next to Witty Pi 4 L3V7's white 2-pin JST-PH 2.0 battery socket.
     2. Hold the battery's white JST-PH 2.0 plug oriented the way it will key into the socket and verify **Red wire aligns with `+`** and **Black wire aligns with `-`**.
     3. *(Best practice)* Verify with a multimeter: red probe on the Red pin, black probe on the Black pin → should read **`+3.7 V` to `+4.2 V`** (positive, no minus sign!).
     4. **If reversed** (very common on third-party 10,000 mAh LiPo packs!): use a needle or fine tweezers to gently lift the tiny white plastic retention tab on **one** pin, slide the metal crimp out, cover it with tape so it cannot touch the other wire, pull the second crimp out, and reinsert both swapped until they click.
2. **Raspberry Pi HQ Camera V1.0 ↔ Pi Zero 2 W (`150 mm` Pi Zero CSI Ribbon):**
   - **Zero soldering**, just watch contact orientation:
     - **Pi Zero 2 W end (22-pin narrow):** Gently pull the black latch outward ~1 mm, slide ribbon in with **silver/copper contacts facing DOWN toward the Pi PCB** (blue stiffener facing UP), push latch firmly closed.
     - **HQ Camera end (15-pin wide):** Lift the black latch, slide ribbon in with **silver/copper contacts facing the camera PCB** (blue stiffener facing away from PCB toward the black latch), push latch closed.
   - Route the ribbon in a **smooth U-bend** through the `+X` cable chute (`28 × 38 mm`) — never fold or sharply crease a CSI flex cable.

---

## 4. Wire Routing Inside the V2.3 Edge-On 3-Tier Case

Follow the assembly order in [hardware/README.md](README.md#one-time-assembly-order):
1. Bolt `WCMCU-2812B-16` ring into `shroud_tube` with `DI/5V/GND/DO` pads at **3 o'clock (`+X`)**, feeding the 3 wires (terminated with female DuPont sockets) out through the `6 × 14 mm` slot, then snap `diffuser_ring` in place.
2. Bolt `electronics_box` onto `shroud_tube`, mount HQ Camera V1.0 with its CSI port facing **`+X`**, and latch the `150 mm` CSI ribbon.
3. Place the `10,000 mAh` LiPo onto Tier 2 ribs with its `JST-PH 2.0` lead exiting toward **`+X`** (recommended for V2.3 — Witty Pi's white `JST-PH 2.0` socket points directly toward `+X`, giving a short `~35–40 mm` run straight up the `+X` chute!).
4. Bolt **Pi Zero 2 W** onto `pi_carrier_plate`'s vertical L-bracket (`4× M2 × 8–10 mm`, GPIO edge DOWN, microSD `-X`, CSI `+X`), then press the `12 mm` extender + **Witty Pi 4 L3V7** firmly onto Pi's 40-pin header so Witty Pi's bare bottom corners rest squarely on the `2× 1.5 mm` landing pads (`USB-C` facing UP `+Z`, `JST-PH 2.0` facing `+X`).
5. Guide the **CSI ribbon**, **3× NeoPixel DuPont wires**, and **LiPo `JST-PH 2.0` lead** up through the **`+X` chute**, tilt `pi_carrier_plate`'s `-X` center tongue under the wedge-lock, and bolt `+X` down (`2× M3 × 10 mm`).
6. Plug in:
   1. `150 mm` CSI ribbon into Pi Zero 2 W (`+X` edge, relaxed gentle 90° sweep — zero creases)
   2. `3×` female DuPont wires horizontally (`-Y`) onto exposed male extender pins **2 (`5V`)**, **6 (`GND`)**, **12 (`GPIO 18`)**
   3. LiPo `JST-PH 2.0` plug into Witty Pi 4 L3V7's `+X` white battery socket *(LAST, after re-verifying `+`/`-` polarity!)*

---

## 5. Pre-Sealing Power-On Smoke-Check Checklist

Before sliding on `electronics_lid`, run these 4 checks on the bench (with `touch /tmp/aquatrack_maintenance` active):

1. **Continuity check (power OFF, battery unplugged):** Measure with a multimeter between Pin 2 (`5V`) and Pin 6 (`GND`) on the header — verify **no dead short** (`> 1 kΩ`).
2. **I2C / Witty Pi 4 L3V7 detection:**
   ```bash
   sudo i2cdetect -y 1
   ```
   Confirm address **`08`** appears.
3. **NeoPixel ring test (6 anti-glare LEDs flash warm white for 2.5 s):**
   ```bash
   sudo ~/aqua_track/water_meter_reader/aqua_env/bin/python ~/aqua_track/water_meter_reader/led.py --test
   ```
   Confirm **6 LEDs** (two side arcs `[1, 2, 3]` and `[12, 13, 14]`, flanking the 3 o'clock solder pads) light cleanly in warm white and turn completely off afterward.
4. **Full hardware + camera + Docker backend self-test:**
   ```bash
   sudo ~/aqua_track/water_meter_reader/aqua_env/bin/python ~/aqua_track/water_meter_reader/capture_and_push.py \
     --backend-url http://<DOCKER_HOST_IP>:8080/api/meter/ingest \
     --self-test
   ```
   Confirm `ALL CHECKS PASSED` (`fw=0x37`, valid LiPo voltage & temp, `NeoPixel ring: OK (driver=rpi_ws281x)`, `Camera driver: OK`, `Backend /health: OK`).
