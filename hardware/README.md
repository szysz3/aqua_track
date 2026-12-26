# AquaTrack 3D Enclosure (Sensus 820)

Parametric OpenSCAD enclosure in [sensus820_aquatrack_mount.scad](3d_models/sensus820_aquatrack_mount.scad): `142 × 75 × 63.9 mm` peak (`150 × 83 mm` across 4 radial M3 ears), support-free across all 4 plates, fitting `180 × 180 mm+` build plates. Mounts the Raspberry Pi Zero 2 W + `12 mm` GPIO extender + Witty Pi 4 L3V7 edge-on above an enclosed 10 Ah LiPo bay, topped by a 2-piece snap-together stepped lid with an exposed rear USB-C port for closed-case charging.

| Printed parts (diffuser ring not shown) | On the meter, from above |
| :---: | :---: |
| ![Shroud tube, electronics box, lid base frame, Pi hood, and Pi carrier plate laid out on a dark surface](../docs/images/printed-parts.jpg) | ![Shroud collar slipped over the meter barrel, with the 12 o'clock lid slot open toward the camera](../docs/images/mounted-top-view.jpg) |

The unit in the photos is printed entirely in white; see the material recommendations below.

## Key Dimensions and Fit

| Component | Measured / Target Spec | Enclosure Geometry |
| :--- | :--- | :--- |
| Sensus 820 barrel | `84.8 mm` OD + `88.4 mm` 10:30 catch tab | `85.8 mm` slip-fit collar (`+1.0 mm`), 12 o'clock `28 mm` open-lid slot, 10:30 `4.2 mm` internal tab relief, 6 o'clock M3 cinch clamp |
| Arducam `LN033` (`M23356H09`) `3.56 mm` lens | `90° HFOV / 67° VFOV` on IMX477 | `66.0 mm` cone places lens front `~55 mm` from dial glass |
| `WCMCU-2812B-16` LED ring | `68.0 mm` OD / `54.0 mm` ID; `4× M2` rect (`36.0 × 53.9 mm`, `64.85 mm` BCD) | `69.2 × 53.2 × 4.4 mm` pocket, `4×` slotted M2 holes + rear M2 hex traps, `6 × 14 mm` wire slot at 3 o'clock, `4×` snap nubs for `0.6 mm` `diffuser_ring` |
| HQ Camera V1.0 | `36.0 mm` M12 collar (tripod block detached) | Tier 1 (`Z = 2.6..12.5 mm`), `37.0 mm` lens bore with `-X`/`+Y` lug notches, underside M2.5 head recesses |
| 10,000 mAh LiPo | `~113–114 × 62–63 × 11 mm` | Tier 2 (`Z = 12.5..24.7 mm`), enclosed `115.5 × 64.4 × 12.2 mm` bay under `pi_carrier_plate` |
| Pi Zero 2 W + `12 mm` extender + Witty Pi 4 L3V7 | `30.0 mm` stack; `45.0 mm` w/ bent female DuPont; `150 mm` CSI | Edge-on vertical `pi_carrier_plate` (`-X` wedge tongue, `2× M3` `+X`), `+10.5 mm` DuPont clearance, `2× 1.5 mm` landing pads under Witty Pi for USB-C plug-in load, `JST-PH 2.0` facing `+X` chute |
| 2-piece stepped lid | `lid_base_frame` + `lid_pi_hood` | `4×` radial M3 thumbscrew ears (12, 6, 3, 9 o'clock), `6×` integral hood snap clips on 45° beveled seat, `17.5 × 6.8 mm` rear USB-C cutout, `-X` button slot, top/bottom TP4056 chimney vents (showing charge LEDs) |

## Print Plates and Slicer Settings

Pre-exported watertight STLs live in [3d_models/stl_output/](3d_models/stl_output) (`4` ready-to-slice plates + `8` individual STLs; `~305–350 g` total). All plates are oriented flat for **0% supports** on a `0.4 mm` nozzle.

> **Note on `electronics_lid.stl`:** `stl_output/electronics_lid.stl` is an assembled preview of `lid_base_frame` + `lid_pi_hood` and is not intended for printing. Print **Plate 2B** (or `lid_base_frame.stl` + `lid_pi_hood.stl` separately).

| Plate STL | Material | Footprint & Weight | Parts | Slicer Settings (`0.4 mm` nozzle) |
| :--- | :--- | :---: | :--- | :--- |
| **Plate 1** — [plate_1_matte_black_shroud.stl](3d_models/stl_output/plate_1_matte_black_shroud.stl) | Matte Black PETG or PLA (reduces dial glare) | `108 × 101 × 86 mm`<br>`~122 g` | `shroud_tube` | `0.20 mm`, 3 walls, 20% infill, supports OFF |
| **Plate 2** — [plate_2_structural_mount_and_box.stl](3d_models/stl_output/plate_2_structural_mount_and_box.stl) | PETG (recommended for garage humidity/temp) | `150 × 160 × 34 mm`<br>`~126 g` | `electronics_box`, `pi_carrier_plate` | `0.20 mm`, 3–4 walls, 25% infill, supports OFF, optional 3–5 mm brim |
| **Plate 2B** — [plate_2b_electronics_lid.stl](3d_models/stl_output/plate_2b_electronics_lid.stl) | PETG (recommended for `1–1.5 W` TP4056 heat) | `150 × 157 × 30 mm`<br>`~55 g` | `lid_base_frame`, `lid_pi_hood` | `0.20 mm`, 3–4 walls (solid snap clips), 20% infill, supports OFF, Arachne recommended |
| **Plate 3** — [plate_3_white_diffuser_ring.stl](3d_models/stl_output/plate_3_white_diffuser_ring.stl) | White / Natural PLA or PETG | `69 × 69 × 0.6 mm`<br>`~1 g` | `diffuser_ring` | `0.20 mm` (3 solid layers), 100% infill, supports OFF |

- **Keep supports disabled**: All overhangs are `≤ 45°`; enabling supports can fuse the `1.0 mm` flex slots beside `lid_pi_hood`'s 6 snap clips.
- **First-layer compensation**: Enable `0.1–0.15 mm` elephant-foot compensation so the 45° hood seat and M3 hex traps fit cleanly.

To regenerate all 4 plates and 8 individual STLs from OpenSCAD (uses local OpenSCAD or Docker `openscad/openscad:bookworm`):

```bash
cd hardware/3d_models
./export_plates.sh
```

## Fasteners

- **11× M3 Allen (DIN 912) bolts + 11× M3 hex nuts**:
  - `4× M3 × 10–16 mm` — `electronics_box` to `shroud_tube`
  - `2× M3 × 10–12 mm` — `pi_carrier_plate` `+X` side
  - `4× M3 × 8–10 mm` *(max `12 mm` to clear rear carrier wall and `+X` chute; optional press-on knobs available separately in `thumbscrew_knobs.stl`)* — radial lid ears (12, 6, 3, 9 o'clock)
  - `1× M3 × 16–20 mm` — 6 o'clock meter cinch clamp
- **4× M2.5 × 8–10 mm screws + 4× M2.5 hex nuts** — HQ Camera V1.0
- **8× M2 bolts + 8× M2 hex nuts**:
  - `4× M2 × 8–10 mm` — Pi Zero 2 W on `pi_carrier_plate`
  - `4× M2 × 6–8 mm` — `WCMCU-2812B-16` LED ring in `shroud_tube`

## Assembly

Open `sensus820_aquatrack_mount.scad` with `render_part = "exploded"`, `"assembled"`, or `"assembled_open"` to inspect fit interactively. See [WIRING.md](WIRING.md) for the GPIO pinout, soldering, LiPo polarity check, and CSI ribbon orientation.

```text
          -Y (6 o'clock / Bottom)                             +Y (12 o'clock / Top)
               ┌──────────────────────[USB-C]───────┐         Z=63.9 mm (lid_pi_hood roof)
               │  lid_pi_hood (chimney vents)       ╲ 45°
               │    ┌──┐    ┌─┐   [USB-C ▲]   ┌─┐    ╲ DuPont
               │    │L-│3.2 │P│   [12mm ext]  │W│  ═══╗╲ ramp
       ┌───────┴────┤br│════│i│═══════════════│i│  DuP╠╩────────────────────────────┐ Z=38.7 mm (lid_base_frame)
       │            │kt│    │0│  30.0 mm pins │t│  ont║  <- 45.0 mm bent DuPont     │ Z=34.0 mm (box rim)
       │            └──┘    └─┘  (GPIO down)  └─┘  ═══╝                             │
  ┌────┼────────────┴──────────────────────────┴────────────────────────────────────┼────┐
  │ear │                    pi_carrier_plate (2.8 mm solid deck)                    │ear │ Z=24.7..27.5 mm
  │box │              TIER 2: 3.7V 10,000 mAh LiPo (115.5 x 64.4 x 12.2 mm)         │box │ Z=12.5..24.7 mm
  │    ├─────────────────────┬─────────────────────────────┬────────────────────────┤    │
  │    │   support ribs      │  TIER 1: HQ Camera V1.0     │  support ribs          │    │ Z=2.6..12.5 mm
  └────┴─────────────────────┴───────┐  37 mm bore ┌───────┴────────────────────────┴────┘ Z=0.0 mm (box floor)
                                     │ shroud_tube │ (66 mm matte-black cone + LED ring)
```

1. Seat `4× M2` hex nuts in `shroud_tube`'s rear pockets, feed the 3 NeoPixel wires through the 3 o'clock `6 × 14 mm` slot, bolt down `WCMCU-2812B-16` with its `DI/5V/GND/DO` pads aligned to the 3 o'clock slot (`4× M2 × 6–8 mm`; the 4 M2 holes are rectangular), and snap in `diffuser_ring`. After step 2 the view from the meter side should look like this, with the cinch-clamp slit at 6 o'clock:

   <img src="../docs/images/led-ring-and-lens.jpg" alt="Camera lens centered inside the diffused 16-LED ring, seen through the shroud" width="420">

2. Bolt `electronics_box` onto `shroud_tube` (`4× M3 × 10 mm`), mount HQ Camera V1.0 (CSI facing `+X`, `4× M2.5`), and latch the `150 mm` CSI ribbon.
3. Insert `2× M3` nuts into the `+X` carrier posts and `4× M3` nuts into the four radial rim slots (12, 6, 3, 9 o'clock).
4. Place the 10,000 mAh LiPo on the Tier 2 ribs with its `JST-PH 2.0` lead exiting `+X`.
5. Seat `4× M2` nuts in `pi_carrier_plate`'s rear pockets and bolt Pi Zero 2 W to the vertical standoffs (GPIO edge down, microSD `-X`, CSI `+X`). Press the `12 mm` extender and Witty Pi 4 L3V7 onto the 40-pin header so Witty Pi's bottom corners rest on the `2× 1.5 mm` landing pads (USB-C facing `+Z`, white `JST-PH 2.0` facing `+X`).
6. Guide the CSI ribbon, 3 NeoPixel DuPont wires, and LiPo lead up through the `+X` chute. Tilt `pi_carrier_plate`'s `-X` tongue under the `-X` wedge catch and fasten `+X` (`2× M3 × 10 mm`).
7. Connect: (a) CSI ribbon to Pi Zero 2 W (gentle 90° sweep, no crease), (b) NeoPixel female DuPont leads onto extender pins **2 (`5V`)**, **6 (`GND`)**, **12 (`GPIO 18`)**, and (c) LiPo `JST-PH 2.0` last after re-verifying `+`/`-` polarity.
8. Run the pre-sealing checks in [WIRING.md](WIRING.md#pre-sealing-smoke-tests), then snap `lid_pi_hood` into `lid_base_frame` (all 6 clips), fit onto `electronics_box`, and fasten the `4×` radial M3 lid bolts (`M3 × 8–10 mm`).

## Closed-Case USB-C Charging

Charge at ambient temperatures `≥ 5 °C` (every ~6–12 months depending on wake interval):
1. Leave AquaTrack mounted and closed on the meter — Witty Pi 4 L3V7 charges at up to `1 A` while keeping scheduled wakes running (`REG 22 = 0` prevents unwanted plug-in boots).
2. Plug a 5 V / 2 A+ USB-C wall charger into the exposed `+Z` USB-C port (a 90° cable keeps clearance tight; note many power banks auto-shut off during the low-current CV taper).
3. Check the Blue (`CHRG`) / Green (`FULL`) LEDs through the top (`+Y`) vent slots (~10–12 h at 1 A), then unplug when finished.

<img src="../docs/images/rear-usb-c.jpg" alt="Rear of the closed enclosure with the Witty Pi USB-C port reachable through the cutout" width="320">
