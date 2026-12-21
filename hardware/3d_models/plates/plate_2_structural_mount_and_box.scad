// ============================================================================
// PRINT PLATE 2 — Compact 3-Tier Electronics Box + Pi Carrier Plate
// ============================================================================
// Filament: PETG or PLA (any color; PETG recommended for garage humidity/heat)
// Layer Height: 0.20 mm | Walls: 3–4 | Infill: 25% | Supports: NONE (0%)
// Footprint: 150.0 x 159.8 mm (fits 180 x 180 mm+ build plates)
// Contains:
//   1. electronics_box  (150 x 83 x 34.0 mm incl. 4x radial M3 lid ears at 12, 6, 3 & 9 o'clock)
//   2. pi_carrier_plate (131.5 x 64.5 x 34.3 mm — edge-on vertical L-bracket w/ 4x M2 mounts, Witty Pi landing pads, -X wedge tongue + dual -X battery corner bays, 2x M3 on +X)
// Note: Optional press-on thumbscrew knobs are exported separately as thumbscrew_knobs.stl.

use <../sensus820_aquatrack_mount.scad>

$fn = 72;
plate_2_box_and_carrier();
