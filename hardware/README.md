# AquaTrack V2.3 — Compact Edge-On 3-Tier Mount with Tool-Less Lid (`OpenSCAD`)

Parametric enclosure in [sensus820_aquatrack_mount.scad](3d_models/sensus820_aquatrack_mount.scad): a **compact `142 × 75 × 64.7 mm` 6-sided monolith** that mounts the **Raspberry Pi Zero 2 W + `12 mm` GPIO pin extender + Witty Pi 4 L3V7 + female DuPont wires** **edge-on (90°)** inside the `75 mm` box width, with a wire-free tool-less cover for quick garage power-bank charging.

## 1. Caliper-Verified Dimensions & Key Design Features

| Feature | Verified Measurement | V2.3 Compact Design |
| :--- | :--- | :--- |
| **Sensus 820 White Barrel OD** | **`84.8 mm`** (caliper-verified) | `meter_bezel_id = 85.8 mm` (`+1.0 mm` easy FDM slip clearance) with a 12 o'clock open-lid anti-rotation slot (`28 mm`) and a 6 o'clock M3 split cinch clamp (M3 Allen counterbore + captive M3 hex nut trap). |
| **10:30 Rear White Catch Tab** | **`88.4 mm`** span (caliper-verified) | Local reinforced outer boss + `4.2 mm` deep internal relief groove at 10:30 clears the tab while staying light-tight. |
| **Arducam `LN033` (`M23356H09`) `3.56 mm` Lens** | `90° HFOV / 67° VFOV` on IMX477 | `shroud_cone_h = 66.0 mm` places the lens front `~55 mm` from the Sensus 820 dial glass — framing the full `~62 mm` dial cleanly and focusing sharply within half a turn. |
| **68 mm 16-LED NeoPixel Ring (`WCMCU-2812B-16`)** | **`68.0 mm` OD / `54.0 mm` ID / `64.85 mm` BCD (`36.0 × 53.9 mm` rect `4× M2`)** | Dedicated **`69.2 mm` OD / `53.2 mm` ID × `4.4 mm`** recessed pocket with **`4× M2` slotted holes + slotted rear M2 hex nut traps** at **`±56.25° / ±123.75°`** (`X = ±18.0, Y = ±27.0 mm`), `Ø5 mm` screw-head reliefs, `6 × 14 mm` wire slot at `0°`, and `4×` snap-in `68.4 mm` nubs for the glue-free `68.8 mm` `diffuser_ring`. |
| **HQ Camera (Tripod Block Detached) + 36 mm M12 Collar** | **`36.0 mm` collar** + clamping lug | Detach the 2-screw tripod block. `37.0 mm` lens bore + dual keyhole clamping-lug notches (`-X` and `+Y`) clear the collar and lug in both 0° and 90° orientations. Tier 1 (`Z = 2.6..12.5 mm`) sits snugly underneath the battery ribs. |
| **Snug Enclosed Middle-Tier LiPo Bay** | **`~113–114 × 62–63 × 11 mm`** 10,000 mAh LiPo | **`115.5 × 64.4 × 12.2 mm`** enclosed bay (`Z = 12.5..24.7 mm`) — only `~1.2–2.5 mm` play on each axis (zero rattle, safe thermal/swelling allowance), locked underneath `pi_carrier_plate`'s smooth solid underside. |
| **Edge-On Pi Zero 2 W + `12 mm` GPIO Extender + Witty Pi 4 L3V7 + DuPont Wires** | **`30.0 mm`** board+extender+pins, **`45.0 mm`** w/ bent female DuPont, **`150 mm`** CSI | Mounted **vertically on its 65 mm GPIO edge** on `pi_carrier_plate` (`36 mm` `-X` wedge tongue, `2× M3` `+X` bolts, `pi_offset_x = -8 mm`). The `45.0 mm` stack+DuPont spans `Y = -22.75..+22.25 mm` inside the `65.5 mm` rim (**`+10.5 mm` spare margin**), Witty Pi's **USB-C + charge LEDs face straight out (`+Z`, `+26.5 mm` above rim)**, white **`JST-PH 2.0` points `+X`** directly toward the `+X` chute (`~35–40 mm` lead run), and **`2× 1.5 mm` corner landing pads** transfer USB-C plug-in load straight into the deck. |
| **Deep Wire-Free Tool-Less Cover (`electronics_lid`)** | **`142 × 75 × 40.0 mm`** telescoping cover (`64.7 mm` total depth) | Slides flush over the `9.3 mm` stepped rim with **zero wires attached** (`+1.9 mm` inner ceiling clearance above USB-C/HDMI shells) and locks via **`2×` knurled M3 thumbscrews** (12 & 6 o'clock local ears). Twists off in 5 seconds for straight-in garage power-bank charging. |

---

## 2. Ready-to-Print Build Plates (0% Supports, Fits `180 × 180 mm+`)

Pre-exported STLs for all 4 plates and 6 individual parts live in [3d_models/stl_output/](3d_models/stl_output).

| Build Plate File | Filament | Parts on Plate | Print Settings |
| :--- | :--- | :--- | :--- |
| **[plate_1_matte_black_shroud.scad](3d_models/plates/plate_1_matte_black_shroud.scad)** | **Matte Black** PETG / PLA | `shroud_tube` (flat on front flange at `Z = 0`; `4× M2` LED mounts + snap diffuser nubs) | `0.20 mm` layer, 3 walls, 20% infill, **No supports** |
| **[plate_2_structural_mount_and_box.scad](3d_models/plates/plate_2_structural_mount_and_box.scad)** | **PETG** (recommended) or PLA | `151.4 × 155.8 mm` footprint:<br>1. `electronics_box` (`142 × 83 × 34.0 mm` incl. radial ears, flat on floor)<br>2. `pi_carrier_plate` (`131.5 × 64.5 × 34.3 mm`, flat, `4× M2` vertical mounts)<br>3. `3× thumbscrew_knob` (`15 mm` OD knurled M3 Allen knobs) | `0.20 mm` layer, 3–4 walls, 25% infill, **No supports** |
| **[plate_2b_electronics_lid.scad](3d_models/plates/plate_2b_electronics_lid.scad)** | **PETG** or PLA (same as Plate 2) | `electronics_lid` (`142 × 83 × 40.0 mm`, upside-down flat on closed roof) | `0.20 mm` layer, 3–4 walls, 20% infill, **No supports** |
| **[plate_3_white_diffuser_ring.scad](3d_models/plates/plate_3_white_diffuser_ring.scad)** | **White / Natural** PLA or PETG | `diffuser_ring` (`68.8 mm` OD / `53.6 mm` ID × `0.6 mm` thick — snaps behind the `4×` pocket nubs) | `0.20 mm` layer (3 solid layers), 100% infill, **No supports** |

### Exporting All Build Plates & Part STLs

```bash
cd hardware/3d_models
./export_plates.sh
```
*(Automatically uses local OpenSCAD if installed, or Docker `openscad/openscad:bookworm` if Docker is running.)*

---

## 3. Fasteners Required

- **9× M3 Allen (DIN 912 Socket Head) Bolts + 9× M3 Hex Nuts**:
  - `4× M3 × 10 mm` (up to `16 mm`) + `4× M3 hex nuts` — Bolt `electronics_box` floor down into the 4 captive M3 hex nut traps on `shroud_tube`'s flange.
  - `2× M3 × 10 mm` (or `12 mm`) + `2× M3 hex nuts` — Bolt `pi_carrier_plate`'s `+X` end down onto the 2 right carrier posts (its `-X` end wedge-locks under the `-X` rim bevel).
  - `2× M3 × 10 mm` (up to `12 mm` max so rear vertical wall stays clear!) + `2× M3 hex nuts` + `2× printed thumbscrew_knob` — Radial tool-less lid thumbscrews at 12 & 6 o'clock (drop nuts into the top-entry rim slots at `Z = 29.8 mm`; press knurled knobs onto the M3 Allen heads).
  - `1× M3 × 16 mm` (or `20 mm`) + `1× M3 hex nut` (+ optional `3rd thumbscrew_knob`) — Cinch the 6 o'clock (`-Y`) split collar clamp around the `84.8 mm` Sensus 820 meter.
- **4× M2.5 Screws + 4× M2.5 Hex Nuts** (reusing the black M2.5 screws from your HQ Camera):
  - `4× M2.5 × 8–10 mm` + `4× M2.5 hex nuts` — Mount HQ Camera V1.0 (`CSI` facing `+X`) on `electronics_box`'s `4.5 mm` standoffs (`shroud_tube`'s mating face has `Ø5.6 × 2.8 mm` clearance recesses so any M2.5 pan head, Allen head, or hex nut sits 100% flush!).
- **8× M2 Bolts + 8× M2 Hex Nuts**:
  - `4× M2 × 8 mm` (or `10 mm`) + `4× M2 hex nuts` — Mount **Pi Zero 2 W** onto `pi_carrier_plate`'s vertical L-bracket wall (`1.9 mm` deep vertex-up rear hex nut traps; zero metal touches the LiPo below!). Fasten Pi Zero 2 W first, then press the `12 mm` gold-pin extender + **Witty Pi 4 L3V7** straight onto Pi's 40-pin header so Witty Pi's bottom corners rest squarely on the `2×` `1.5 mm` landing pads.
  - `4× M2 × 6 mm` (or `8 mm`) + `4× M2 hex nuts` — Mount the `WCMCU-2812B-16` 16-LED ring (`DI/5V/GND/DO` pads aligned with the 3 o'clock `6 × 14 mm` wire slot — `53.9 mm` wide hole pair spans `±Y` across the pads, `36.0 mm` narrow pair spans `±X`) into `shroud_tube`'s 4 flush rear M2 hex nut traps (`electronics_box` has matching underside bolt-tip reliefs for `M2 × 8 mm`).

---

## 4. Assembly & Garage Power-Bank Charging Workflow

### Edge-On V2.3 Cross-Section (Y–Z Plane)

*(Open `sensus820_aquatrack_mount.scad` in OpenSCAD with `render_part = "exploded"`, `"assembled"`, or `"assembled_open"` to orbit the 3D stack interactively.)*

```text
          -Y (6 o'clock / Bottom)                             +Y (12 o'clock / Top)
       ┌────────────────────────────────────────────────────────────────────────────┐ Z=64.7 mm (lid roof)
       │                   electronics_lid (40.0 mm, wire-free cover)               │ (inner ceiling 62.4 mm)
       │    ┌──┐    ┌─┐   [USB-C ▲]   ┌─┐  ◄── Z=59.0..60.5 (+1.9 mm clear!)        │
       │    │  │    │P│   + LEDs ▲    │W│      (JST-PH 2.0 exits +X -> chute!)      │
       │    │L-│3.2 │i│               │i│                                           │
       │    │br│════│0│   [12mm ext]  │t│  ═══╗                                     │
       │    │kt│    │2│═══════════════│t│  DuP╠═══╗  ◄── 45.0 mm bent DuPont        │
       │    │  │    │W│  30.0 mm pins │y│  ont║   ║      (+10.5 mm clear to rim!)   │
       │    └──┘    └─┘  (GPIO down)  └─┘  ═══╝   ▼                                 │ Z=34.0 mm (box rim)
       │    ▲ 4.0mm gap clears M3x12   ▲ 2x 1.5mm flat Witty Pi landing pads        │
  ┌────┼───┴───────────────────────────┴────────────────────────────────────────────┼────┐
  │ear │                    pi_carrier_plate (2.8 mm solid deck)                    │ear │ Z=24.7..27.5 mm
  │    ├────────────────────────────────────────────────────────────────────────────┤    │
  │box │              TIER 2: 3.7V 10,000 mAh LiPo (115.5 × 64.4 × 12.2 mm)         │box │ Z=12.5..24.7 mm
  │    ├─────────────────────┬─────────────────────────────┬────────────────────────┤    │
  │    │   support ribs      │  TIER 1: HQ Camera V1.0     │  support ribs          │    │ Z=2.6..12.5 mm
  └────┴─────────────────────┴───────┐  37 mm bore ┌───────┴────────────────────────┴────┘ Z=0.0 mm (box floor)
                                     │ shroud_tube │ (66 mm matte-black cone + LED ring)
```

### One-Time Assembly Order
> **Wiring & DuPont Guide**: See [WIRING.md](WIRING.md) for the full 40-pin GPIO pinout, 3-wire `WCMCU-2812B-16` DuPont hookup onto the `12 mm` extender pins, LiPo JST-PH 2.0 polarity check, CSI ribbon orientation, and pre-sealing smoke-test checklist.

1. Drop `4× M2` hex nuts into `shroud_tube`'s flush rear hex pockets, feed the LED ring's 3 wires through the 3 o'clock `6 × 14 mm` slot, bolt the `WCMCU-2812B-16` ring down (`4× M2 × 6–8 mm`), and snap `diffuser_ring` in behind the 4 pocket nubs.
2. Bolt `electronics_box` onto `shroud_tube` (`4× M3 × 10 mm`), mount HQ Camera V1.0 (`CSI` facing `+X`, `4× M2.5`), and plug in the `150 mm` CSI ribbon (`+X`).
3. Slide `2× M3` hex nuts into the 2 right-side inward carrier post slots, and drop `2× M3` hex nuts into the 12 & 6 o'clock radial rim slots.
4. Drop the `10,000 mAh` LiPo snugly onto the 7 Tier 2 ribs with its **`JST-PH 2.0` lead exiting toward `+X`** (recommended for V2.3 — routes straight up through the `+X` chute directly into Witty Pi's `+X`-facing `JST-PH 2.0` socket in `~35–40 mm`! Dual open `-X` corner bays remain preserved if you ever orient the cell `-X`).
5. On the bench, drop `4× M2` hex nuts into `pi_carrier_plate`'s rear vertex-up hex traps and bolt **Pi Zero 2 W** onto the vertical standoffs (`4× M2 × 8–10 mm`, **GPIO edge DOWN**, microSD facing `-X`, CSI facing `+X`). Press the `12 mm` gold-pin extender + **Witty Pi 4 L3V7** straight onto Pi's 40-pin header so Witty Pi's bare bottom corners rest cleanly on the `2×` `1.5 mm` landing pads (`USB-C` facing straight UP `+Z`, white `JST-PH 2.0` facing `+X`).
6. Route the CSI ribbon, `3×` NeoPixel female DuPont wires, and LiPo `JST-PH 2.0` lead up through the `+X` chute. Tilt `pi_carrier_plate`'s `-X` center tongue (`Y = ±18 mm`) under the `-X` wedge-lock catch and bolt `+X` down (`2× M3 × 10 mm`).
7. Plug in:
   - `150 mm` CSI ribbon into Pi Zero 2 W (`+X` edge, smooth gentle 90° sweep — zero creases),
   - `3×` female DuPont wires horizontally (`-Y`) onto Witty Pi's exposed male extender pins **2 (`5V`)**, **6 (`GND`)**, **12 (`GPIO 18`)**,
   - LiPo `JST-PH 2.0` plug into Witty Pi's `+X` white battery socket *(LAST, after verifying `+`/`-` polarity!)*.
8. Slide the `40.0 mm` `electronics_lid` straight on and finger-tighten the `2×` knurled M3 thumbscrews (`M3 × 10–12 mm`).

### Charging in the Garage (`≥ 5 °C`, Once Every ~6–12 Months)
1. Leave AquaTrack **mounted on the Sensus 820 water meter** (zero refocusing, zero missed readings!).
2. Twist off the **`2×` knurled M3 thumbscrews** with bare fingers and pull the **wire-free `electronics_lid`** straight off (`+Z`).
3. Plug a USB power bank's **USB-C cable straight down (`-Z`)** directly into **Witty Pi 4 L3V7's upward-facing USB-C port** (perched `+26.5 mm` above the `34.0 mm` rim; downward plug-in force transfers straight through Witty Pi's PCB corners into the printed landing pads, with open-air cooling and clear view of the charge/`FULL` LEDs).
4. Once Witty Pi's **Green/`FULL` LED** lights up (~10–12h at 1A), unplug the power bank, slide `electronics_lid` back on, and finger-tighten the `2×` thumbscrews.
