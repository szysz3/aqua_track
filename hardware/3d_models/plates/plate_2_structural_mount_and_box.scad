// ============================================================================
// PRINT PLATE 2 — Compact 3-Tier Electronics Box + Pi Carrier + Thumbscrew Knobs
// ============================================================================
// Filament: PETG or PLA (any color; PETG recommended for garage humidity/heat)
// Layer Height: 0.20 mm | Walls: 3–4 | Infill: 25% | Supports: NONE (0%)
// Footprint: 152 x 156 mm (fits EVERY 180x180mm+ build plate with huge margin!)
// Contains:
//   1. electronics_box  (142 x 83 x 34.0 mm — snug 115.5x64.4x12.2 mm LiPo bay, zero rattle!)
//   2. pi_carrier_plate (131.5 x 64.5 x 34.3 mm — V2.3 edge-on vertical L-bracket w/ 4x horizontal M2 mounts, Witty Pi landing pads, -X wedge tongue + dual -X battery corner bays, 2x M3 on +X!)
//   3. 3x thumbscrew_knob (15 mm knurled press-fit M3 Allen head knobs — 2x lid + 1x optional clamp)

use <../sensus820_aquatrack_mount.scad>

$fn = 72;
plate_2_box_and_carrier();
