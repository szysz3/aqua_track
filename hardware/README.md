# AquaTrack V2.3 — Compact Edge-On 3-Tier Mount with 2-Piece Stepped Lid (`OpenSCAD`)

Parametric enclosure in [sensus820_aquatrack_mount.scad](3d_models/sensus820_aquatrack_mount.scad): a **compact `142 × 75 × 63.9 mm` peak enclosure** (`150 × 83 mm` across `4×` radial M3 ears, **0% supports** across all plates) that mounts the **Raspberry Pi Zero 2 W + `12 mm` GPIO pin extender + Witty Pi 4 L3V7 + female DuPont wires** **edge-on (90°)** inside the `75 mm` box width, topped by a **0%-support 2-piece snap-together stepped lid** (`−40%` lid volume vs. full-height bucket) with an exposed rear USB-C port for closed-case garage charging.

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
| **Compact 0%-Support 2-Piece Stepped Cover w/ External USB-C (`lid_base_frame` + `lid_pi_hood` + `usbc_dust_plug`)** | **`150 × 83 × 39.2 mm`** incl. `4×` radial ears (`63.9 mm` peak depth, **`−40%` lid volume**, **0% supports**) | 100% support-free cover secured on **all 4 sides (12, 6, 3 & 9 o’clock)** via `4×` knurled M3 thumbscrews (`lid_base_frame` stops cleanly at `14.0 mm` — `25.3 mm` thinner wings, no tall vertical ears!). `lid_pi_hood` snaps into `lid_base_frame`’s 45° beveled seat via `6×` integral elastic clips (USB-C push force presses solidly into the deck), wraps the Pi/Witty/CSI ridge (`95.5 × 38.5 mm`) + 45° left DuPont ramp, and exposes **Witty Pi 4 L3V7’s slim rear USB-C port** (`17.5 × 6.8 mm`, verified against UUGear `WittyPi4L3V7.step`), a `-X` tactile button access slot, top/bottom passive TP4056 chimney vents (which also reveal the Blue/Green charge LEDs), and an optional press-fit `usbc_dust_plug`. |

---

## 2. Ready-to-Print Build Plates & Slicer Settings (0% Supports, Fits `180 × 180 mm+`)

Pre-exported, 100% watertight (`0` non-manifold edges) STLs for all **4 build plates** and **9 individual parts** live in [3d_models/stl_output/](3d_models/stl_output). Every plate is already oriented flat in its intended print orientation with **0% supports** and fits any `180 × 180 mm+` build plate (`~286 cm³` / **`~310–355 g` total filament** across all 4 plates).

| Plate & Ready-to-Slice STL | Filament | Bed Footprint & Est. Weight | Parts on Plate | Slicer Settings (`0.4 mm` Nozzle) |
| :--- | :--- | :---: | :--- | :--- |
| **Plate 1 — Optical Shroud**<br>[plate_1_matte_black_shroud.stl](3d_models/stl_output/plate_1_matte_black_shroud.stl)<br>*([.scad](3d_models/plates/plate_1_matte_black_shroud.scad))* | **Matte Black** PETG or PLA *(matte finish minimizes dial glare)* | `108.0 × 100.8 × 86.0 mm`<br>`~122 g` (`112.9 cm³`) | `shroud_tube` (upside-down flat on front flange at `Z = 0`; `4× M2` LED mounts + snap diffuser nubs) | `0.20 mm` layer, **3 walls**, `20%` gyroid/grid infill, **Supports: OFF (0%)**, no brim needed |
| **Plate 2 — Box, Carrier & Knobs**<br>[plate_2_structural_mount_and_box.stl](3d_models/stl_output/plate_2_structural_mount_and_box.stl)<br>*([.scad](3d_models/plates/plate_2_structural_mount_and_box.scad))* | **PETG** *(recommended for garage humidity & thermal headroom)* | `150.8 × 167.3 × 34.3 mm`<br>`~130 g` (`120.2 cm³`) | 1. `electronics_box` (`150 × 83 × 34.0 mm` incl. `4×` radial ears, flat on floor)<br>2. `pi_carrier_plate` (`131.5 × 64.5 × 34.3 mm`, flat on underside)<br>3. `5× thumbscrew_knob` (`4×` lid + `1×` optional meter clamp) | `0.20 mm` layer, **3–4 walls**, `25%` infill, **Supports: OFF (0%)**, outer brim optional (`3–5 mm`) on `electronics_box` if prone to PETG corner lift |
| **Plate 2B — 2-Piece Stepped Lid**<br>[plate_2b_electronics_lid.stl](3d_models/stl_output/plate_2b_electronics_lid.stl)<br>*([.scad](3d_models/plates/plate_2b_electronics_lid.scad))* | **PETG** *(strongly recommended for `1–1.5 W` TP4056 charging heat)* | `150.0 × 156.9 × 30.4 mm`<br>`~56 g` (`51.7 cm³`) | 1. `lid_base_frame` (`150 × 83 × 14.0 mm` incl. `4×` ears, upside-down flat on deck)<br>2. `lid_pi_hood` (`98.3 × 63.8 × 30.4 mm`, upside-down flat on rear USB-C roof)<br>3. `usbc_dust_plug` (`20.7 × 10.0 mm` optional press-fit USB-C cap; delete in slicer if unwanted) | `0.20 mm` layer, **3–4 walls** *(makes `1.2 mm` snap clips solid perimeters)*, `20%` infill, **Supports: OFF (0%)**, Arachne wall generator recommended |
| **Plate 3 — LED Diffuser Ring**<br>[plate_3_white_diffuser_ring.stl](3d_models/stl_output/plate_3_white_diffuser_ring.stl)<br>*([.scad](3d_models/plates/plate_3_white_diffuser_ring.scad))* | **White / Natural** PLA or PETG | `68.8 × 68.8 × 0.6 mm`<br>`~1 g` (`0.9 cm³`) | `diffuser_ring` (`68.8 mm` OD / `53.6 mm` ID × `0.6 mm` thick — snaps behind the `4×` shroud nubs) | `0.20 mm` layer (**3 solid layers**), `100%` infill, **Supports: OFF (0%)** |

> **Slicing Tips & Fit Checks:**
> - **Do not enable supports** on any plate — every overhang is `≤ 45°` (only tiny `2.4–7.5 mm` bridges over vent slots, button slot, and `Ø3.4 mm` screw holes). Enabling supports can fuse the `1.0 mm` flex slots flanking `lid_pi_hood`’s `6×` snap-fit clips.
> - **Snap-fit & nut-trap tolerances:** Designed for a calibrated `0.4 mm` nozzle (`0.25 mm` per-side window clearance, `0.35 mm` rim slip fit, `5.65–5.75 mm` M3 hex traps). Avoid elephant-foot squish on layer 1 (enable `0.1–0.15 mm` elephant-foot compensation in your slicer) so the `45°` hood seat and `usbc_dust_plug` press together cleanly.
> - **Larger printers (`256 × 256 mm+`):** You can optionally combine Plate 2 and Plate 2B into fewer print jobs in your slicer using the individual STLs in [3d_models/stl_output/](3d_models/stl_output) (keep Plate 1 matte black and Plate 3 white separate).
> - **Upgrading an existing V2.3 build?** `shroud_tube`, `diffuser_ring`, and `pi_carrier_plate` are **100% unchanged** — you only need to print [electronics_box.stl](3d_models/stl_output/electronics_box.stl) (`~99 g`), [plate_2b_electronics_lid.stl](3d_models/stl_output/plate_2b_electronics_lid.stl) (`~56 g`), and `2×` extra knobs from [thumbscrew_knobs.stl](3d_models/stl_output/thumbscrew_knobs.stl) (`~2 g`).

### Exporting All Build Plates & Part STLs

```bash
cd hardware/3d_models
./export_plates.sh
```
*(Automatically uses local OpenSCAD if installed, or Docker `openscad/openscad:bookworm` if Docker is running.)*

---

## 3. Fasteners Required

- **11× M3 Allen (DIN 912 Socket Head) Bolts + 11× M3 Hex Nuts**:
  - `4× M3 × 10 mm` (up to `16 mm`) + `4× M3 hex nuts` — Bolt `electronics_box` floor down into the 4 captive M3 hex nut traps on `shroud_tube`'s flange.
  - `2× M3 × 10 mm` (or `12 mm`) + `2× M3 hex nuts` — Bolt `pi_carrier_plate`'s `+X` end down onto the 2 right carrier posts (its `-X` end wedge-locks under the `-X` rim bevel).
  - `4× M3 × 10 mm` *(up to `12 mm` max so rear vertical wall & `+X` chute stay clear! With `thumbscrew_knob`'s `1.2 mm` base, `M3 × 10 mm` sits dead flush with the inner rim wall!)* + `4× M3 hex nuts` + `4× printed thumbscrew_knob` — Radial tool-less lid thumbscrews on all 4 sides (12, 6, 3 & 9 o'clock; drop nuts into the 4 top-entry rim slots at `Z = 29.8 mm`).
  - `1× M3 × 16 mm` (or `20 mm`) + `1× M3 hex nut` (+ optional `5th thumbscrew_knob`) — Cinch the 6 o'clock (`-Y`) split collar clamp around the `84.8 mm` Sensus 820 meter.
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
               ┌──────────────────────[USB-C]───────┐         Z=63.9 mm (lid_pi_hood roof)
               │  lid_pi_hood (chimney vents)       ╲ 45°     (inner ceiling 61.7 mm)
               │    ┌──┐    ┌─┐   [USB-C ▲]   ┌─┐    ╲ DuPont
               │    │  │    │P│               │W│     ╲ ramp
               │    │L-│3.2 │i│               │i│      ╲
               │    │br│════│0│   [12mm ext]  │t│  ═══╗ ╲
       ┌───────┴────┤kt│    │2│═══════════════│t│  DuP╠══╩──────────────────────────┐ Z=38.7 mm (lid_base_frame)
       │            │  │    │W│  30.0 mm pins │y│  ont║  ◄── 45.0 mm bent DuPont    │ (inner 36.3 mm)
       │            └──┘    └─┘  (GPIO down)  └─┘  ═══╝                             │ Z=34.0 mm (box rim)
       │            ▲ 4.0mm gap clears M3x12   ▲ 2x 1.5mm flat Witty Pi landing pads│
  ┌────┼────────────┴──────────────────────────┴────────────────────────────────────┼────┐
  │ear │                    pi_carrier_plate (2.8 mm solid deck)                    │ear │ Z=24.7..27.5 mm
  │(4x)├────────────────────────────────────────────────────────────────────────────┤(4x)│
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
3. Slide `2× M3` hex nuts into the 2 right-side inward carrier post slots, and drop `4× M3` hex nuts into the 12, 6, 3 & 9 o'clock radial rim slots.
4. Drop the `10,000 mAh` LiPo snugly onto the 7 Tier 2 ribs with its **`JST-PH 2.0` lead exiting toward `+X`** (recommended for V2.3 — routes straight up through the `+X` chute directly into Witty Pi's `+X`-facing `JST-PH 2.0` socket in `~35–40 mm`! Dual open `-X` corner bays remain preserved if you ever orient the cell `-X`).
5. On the bench, drop `4× M2` hex nuts into `pi_carrier_plate`'s rear vertex-up hex traps and bolt **Pi Zero 2 W** onto the vertical standoffs (`4× M2 × 8–10 mm`, **GPIO edge DOWN**, microSD facing `-X`, CSI facing `+X`). Press the `12 mm` gold-pin extender + **Witty Pi 4 L3V7** straight onto Pi's 40-pin header so Witty Pi's bare bottom corners rest cleanly on the `2×` `1.5 mm` landing pads (`USB-C` facing straight UP `+Z`, white `JST-PH 2.0` facing `+X`).
6. Route the CSI ribbon, `3×` NeoPixel female DuPont wires, and LiPo `JST-PH 2.0` lead up through the `+X` chute. Tilt `pi_carrier_plate`'s `-X` center tongue (`Y = ±18 mm`) under the `-X` wedge-lock catch and bolt `+X` down (`2× M3 × 10 mm`).
7. Plug in:
   - `150 mm` CSI ribbon into Pi Zero 2 W (`+X` edge, smooth gentle 90° sweep — zero creases),
   - `3×` female DuPont wires horizontally (`-Y`) onto Witty Pi's exposed male extender pins **2 (`5V`)**, **6 (`GND`)**, **12 (`GPIO 18`)**,
   - LiPo `JST-PH 2.0` plug into Witty Pi's `+X` white battery socket *(LAST, after verifying `+`/`-` polarity!)*.
8. Snap `lid_pi_hood` straight down into `lid_base_frame` until all `6×` clips click, slide the assembled cover onto `electronics_box`, and finger-tighten all `4×` knurled M3 thumbscrews (`M3 × 10 mm`, max `12 mm`).

### Charging in the Garage (`≥ 5 °C`, Once Every ~6–12 Months)
1. Leave AquaTrack **mounted and closed on the Sensus 820 water meter** (zero refocusing, zero missed readings — Witty Pi 4 L3V7’s UPS power-path charges the LiPo at up to `1 A` while scheduled wakes keep running normally, and `REG 22 = 0` prevents unwanted boots on plug-in!).
2. Pop out the optional **`usbc_dust_plug`** (if installed) and plug a **5 V / 2 A+ USB-C wall charger** *(or power bank; note many power banks auto-shut off during the final low-current CV taper)* directly into **Witty Pi 4 L3V7’s exposed rear (`+Z`) USB-C port** (a 90° right-angle USB-C cable keeps the wire flush; straight-in force transfers cleanly through Witty Pi’s PCB corners into the printed landing pads, while top/bottom passive chimney vents dissipate the `~1–1.5 W` TP4056 charging heat).
3. Monitor Witty Pi’s **Blue (`CHRG`) / Green (`FULL`) LEDs** through the top (`+Y`) vent slots. Once **Green (`FULL`)** lights (~10–12 h at 1 A), unplug USB-C and snap `usbc_dust_plug` back in. *(Need microSD access? The `4×` knurled M3 thumbscrews twist off in seconds!)*
