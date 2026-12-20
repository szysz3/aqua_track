// ============================================================================
// PRINT PLATE 2B — 0%-Support 2-Piece Snap-Together Stepped Lid + USB-C Plug
// ============================================================================
// Filament: PETG strongly recommended (thermal headroom during 1A TP4056 charging)
// Layer Height: 0.20 mm | Walls: 3–4 | Infill: 20% | Supports: NONE (0%)!
// Footprint: 150 x 157 x 30.4 mm (fits EVERY 180x180mm+ bed; delete dust plug if unwanted)
// Contains (4-sided M3 radial ears at 12, 6, 3 & 9 o'clock — ~40% smaller lid volume!):
//   1. lid_base_frame — 150 x 83 x 14.0 mm low rim frame w/ 4x ears & 45° window (0% supports)
//   2. lid_pi_hood    — 98.3 x 63.8 x 30.4 mm Pi/Witty/CSI ridge w/ 45° DuPont ramp,
//                       6x integral snap clips, slim rear USB-C port (17.5 x 6.8 mm),
//                       -X button slot, and top/bottom passive TP4056 chimney vents (0% supports)
//   3. usbc_dust_plug — optional press-fit dust cap for the rear USB-C port (0% supports)

use <../sensus820_aquatrack_mount.scad>

$fn = 72;
plate_2b_lid();
