// ============================================================================
// AquaTrack — Compact 3-Tier Mount for Sensus 820 Water Meter
// ============================================================================
// Compact enclosure (142 x 75 x 63.9 mm peak; 150 x 83 mm across 4x M3 ears):
// enclosed 6-sided battery bay, 4x M2 LED ring mounts, snap-in diffuser ring,
// edge-on vertical Pi Zero 2 W + 12 mm GPIO extender + Witty Pi 4 L3V7 carrier
// with female DuPont clearance, 4-sided thumbscrew cover, and exposed rear
// (+Z) Witty Pi 4 L3V7 USB-C charging port.
//
// Design overview:
//   1. Sensus 820 Shroud Tube (Plate 1):
//      -> 85.8 mm ID slip-fit collar, 10:30 catch tab relief, 12 o'clock lid slot,
//         6 o'clock M3 cinch clamp, 66 mm optical cone, 4x M3 rear hex traps.
//      -> 69.2 mm OD / 53.2 mm ID recessed pocket for WCMCU-2812B-16 (68 x 54 mm)
//         with 4x radially slotted M2 holes & matching slotted rear M2 hex traps
//         on the rectangular 3/5/3/5-LED pattern (±56.25°/±123.75° -> 36.0 x
//         53.9 mm centers on 64.85 mm BCD), Ø5 mm screw-head reliefs, 6x14 mm wire
//         slot at 0°, 4x Ø5.6x2.8 mm HQ M2.5 head recesses, and 4x diffuser nubs.
//   2. Compact 3-Tier Low-Rim Electronics Box (142 x 75 x 34.0 mm; 150 x 83 mm
//      across 4x radial M3 lid ears):
//      -> Tier 1 (Z = 2.6..12.5 mm): HQ Camera V1.0 on 2.6 mm solid floor.
//      -> Tier 2 (Z = 12.5..24.7 mm): Enclosed 10,000 mAh LiPo bay
//         (115.5 x 64.4 x 12.2 mm for ~113-114 x 62-63 x 11 mm LiPo).
//      -> Stepped telescoping overlap rim (Z = 24.7..34.0 mm) with 4x reinforced
//         radial M3 thumbscrew bosses at 12, 6, 3 & 9 o'clock (2.0 mm outer / 1.5 mm inner).
//   3. Edge-On Vertical Pi Carrier Plate (Z = 24.7..59.0 mm; 0% supports):
//      -> 2.8 mm flat deck tilts under the -X 45° wedge-lock (36 mm center
//         tongue, 2.25 mm shelf, +0.42 mm tilt clearance) and bolts at +X
//         with 2x M3.
//      -> Vertical L-bracket wall at Y = -28.75..-25.95 mm (4.0 mm clear of -Y
//         rim & 6 o'clock radial M3x12 thumbscrew) with 4x horizontal 3.2 mm M2
//         standoffs (solid lower piers + 45° upper gussets, vertex-up rear M2
//         hex nut traps -> 0% supports) and 2x rear stiffening ribs.
//      -> Stands Pi Zero 2 W + 12 mm GPIO extender + Witty Pi 4 L3V7 edge-on
//         (GPIO edge DOWN at Z = 29.0 mm, USB-C edge UP at Z = 59.0..60.5 mm):
//           * 30.0 mm board+extender+pin stack spans Y = -22.75..+7.25 mm
//           * 45.0 mm bent female DuPont wires span Y = -22.75..+22.25 mm
//             -> +10.5 mm spare margin inside rim (+13.05 mm inside lid)
//           * Witty Pi USB-C + charge LEDs face straight out (+Z), +26.5 mm above rim
//           * Witty Pi white JST-PH 2.0 exits +X directly toward the +X chute
//           * 2x 1.5 mm flat Witty Pi corner landing pads absorb USB-C push forces
//   4. 2-Piece Snap-Together Stepped Cover (lid_base_frame + lid_pi_hood +
//      optional usbc_dust_plug, Z = 24.7..63.9 mm, 0% supports):
//      -> Piece A (lid_base_frame): 14.0 mm base rim & 4x radial M3 ears
//         (12, 6, 3 & 9 o'clock) with a 45° chamfered seating window.
//      -> Piece B (lid_pi_hood): 95.5 x 38.5 mm Pi/Witty/CSI ridge + 45° left
//         DuPont ramp + 45° perimeter seating collar + 6x integral cantilever
//         snap-fit clips (prints flat upside-down, 0% supports).
//      -> Exposes rear (+Z) USB-C port (17.5 x 6.8 mm, verified against UUGear
//         WittyPi4L3V7.step), -X button access slot, passive TP4056 chimney vents
//         (also revealing Blue/Green charge LEDs), and optional usbc_dust_plug.
//
// Support-Free Build Plates (0% supports on all plates; fits 180 x 180 mm+):
//   - Plate 1  (Matte Black):   shroud_tube
//   - Plate 2  (PETG/PLA):      electronics_box + pi_carrier_plate (optional thumbscrew_knobs.stl separate)
//   - Plate 2B (PETG/PLA):      lid_base_frame + lid_pi_hood + usbc_dust_plug (150 x 157 mm)
//   - Plate 3  (White/Natural): diffuser_ring (0.6 mm snap-in)
// ============================================================================

/* [Render / Plate Selection] */
render_part = "assembled"; // ["assembled", "assembled_open", "exploded", "plate_1_black_shroud", "plate_2_box_and_carrier", "plate_2b_lid", "plate_3_white_diffuser", "shroud_tube", "electronics_box", "pi_carrier_plate", "electronics_lid", "lid_base_frame", "lid_pi_hood", "usbc_dust_plug", "thumbscrew_knobs", "diffuser_ring"]

/* [Sensus 820 Caliper Measurements] */
// True barrel OD = 84.8 mm -> +1.0 mm easy FDM slip clearance
meter_bezel_id = 85.8;
// Depth of gripping collar around the Sensus 820 white cylinder
meter_collar_h = 20.0;
// 12 o'clock (+Y) open slot for flip-up lid hinge & open lid (anti-rotation lock)
hinge_slot_w = 28.0;
hinge_slot_h = 16.5;
// 6 o'clock (-Y) bottom lid latch clearance notch
bottom_latch_w = 12.0;
// Optical cone length tuned for Arducam LN033 (3.56 mm) -> ~55 mm lens-to-glass working distance
shroud_cone_h = 66.0;
// Collar & cone wall thickness
collar_wall_t = 3.0;

/* [68 mm LED Ring (WCMCU-2812B-16) & 36 mm Arducam M12 Collar] */
// Arducam M12 knurled collar (36.0 mm OD + 1.0 mm fit; preserves solid floor around HQ M2.5 holes)
m12_barrel_d = 37.0;
// 16-LED WCMCU-2812B-16 ring (68.0 mm OD / 54.0 mm ID / 3.5 mm thick)
// 69.2 mm pocket OD + 68.4 mm snap nubs -> rigid 68.0 mm PCB drops straight in (+0.4 mm clear)
// while flexible 68.8 mm diffuser_ring snaps securely behind the 4x nubs with zero glue!
neopixel_od = 69.2;
neopixel_id = 53.2;
// 4x M2 holes on WCMCU-2812B-16 are RECTANGULAR (3/5/3/5 LEDs -> ±56.25° & ±123.75° from 0° wire pads):
// Caliper-verified: 64.85 mm BCD (Ø2.25 mm), 53.9 mm centers across wire pads & 36.0 mm centers across silkscreen.
neopixel_hole_bcd = 64.85;
neopixel_hole_angles = [56.25, 123.75, -123.75, -56.25];
// Seats 3.5 mm LED ring + 0.6 mm snap-in diffuser_ring flush inside shroud ceiling
neopixel_pocket_h = 4.4;
// Raspberry Pi HQ Camera V1.0 M2.5 mounting hole pitch (30.0 x 30.0 mm)
hq_cam_hole_pitch = 30.0;

/* [Compact 3-Tier Low-Rim Electronics Box + Snug 113x62x11mm LiPo Bay + Tool-Less Lid] */
wall_t = 2.6;
floor_t = 2.6;
// Compact outer box & flush lid footprint (142 x 75 mm -> snug 115.5 x 64.4 x 12.2 mm LiPo bay!)
box_outer_x = 142.0;
box_outer_y = 75.0;
// Vertical Z-stack inside electronics_box:
//   0.0..2.6   solid floor
//   2.6..12.5  Tier 1: HQ Camera on 4.5 mm standoffs (PCB top 8.7, CSI ~11.0 -> 1.5 mm clear!)
//   12.5..24.7 Tier 2: Snug 12.2 mm bay for ~11 mm thick 10,000 mAh LiPo (+1.2 mm safe swell room!)
//   24.7..34.0 Stepped telescoping overlap rim (9.3 mm tall) + 4x radial M3 lid bosses (Z = 29.8)
batt_floor_z = 12.5;
carrier_z = 24.7;          // Outer shoulder height where lid skirt seats & pi_carrier_plate rests
box_rim_z = 34.0;          // Top of stepped overlap rim (stays +8.8 mm BELOW Witty Pi PCB!)

// Lid geometry (0%-support 2-piece snap-together 2A-Stepped drop-in cover over existing Z = 24.7..34.0 mm rim)
lid_wall_t = 2.2;
lid_fit_gap = 0.35;        // Per-side slip clearance between rim and lid skirt (UNCHANGED for drop-in fit!)
lid_roof_t = 2.2;
lid_base_h = 14.0;         // Piece A (lid_base_frame) height (Z_box = 38.7 mm; inner 36.3 mm clears 34.0 rim & 34.5 pins!)
lid_base_deck_t = 2.4;     // Piece A top deck thickness (1.4 mm 45° bevel seat + 1.0 mm vertical locking throat)
lid_hood_seat_bevel = 1.4; // 45° load-bearing seating collar around Piece B (0% supports; transfers USB-C push into deck!)
lid_hood_fit_gap = 0.25;   // Per-side assembly clearance between Piece A window & Piece B neck
lid_total_h = 39.2;        // Piece B (lid_pi_hood) top (Z_box = 63.9 mm; inner ceiling 61.7 mm -> +1.8 mm over USB-C, +1.2 mm over HDMI!)
lid_screw_z = 29.8;        // Radial M3 thumbscrew axis (5.1 mm above shoulder, safely above LiPo)
// Local external 12 & 6 o'clock radial thumbscrew ear dimensions (UNCHANGED for box compatibility; stop at lid_base_h!)
lid_ear_w = 16.0;          // Width along X (matches Ø15 mm thumbscrew knob)
lid_ear_protrude = 4.0;    // Outward bump -> ±41.5 mm ONLY at X = ±8 mm (gives 2.0 mm outer & 1.5 mm inner boss walls!)

// 2A-Stepped Pi/Witty/CSI Ridge & External USB-C Charging Port (verified against UUGear WittyPi4L3V7.step!)
//   WittyPi4L3V7.step mapped to AquaTrack box frame (X_box = +24.5 - X_step, Z_box = 29.0 + Y_step):
//     - J1 USB-C receptacle: X_box = +13.30 mm (±4.47), Z_box = 53.0..59.9 mm, center Y ≈ -6.35 mm (-7.85..-3.85 across extenders)
//     - P6 JST-PH 2.0:       X_box = +21.14 mm (exits +X), Z_box = 48.10 mm (±4.5 mm), front Y up to +0.4 mm
//     - K1 Push button:      X_box = -40.92 mm (exits -X), Z_box = 44.20 mm
//     - D4/D5 Charge LEDs:   X_box = +22.75 mm, Z_box = 38.35 & 50.05 mm (Blue=CHRG, Green=FULL)
//     - U5 TP4056 charger:   X_box = +9.62 mm,  Z_box = 38.00 mm (1.0-1.5 W linear heat during 1A charge)
lid_ridge_x_min = -45.5;   // Inner -43.3 mm (+2.38 mm clear of -X K1 button at -40.92 mm)
lid_ridge_x_max = 50.0;    // Inner +47.8 mm (+23.3 mm past Pi CSI +24.5; 9.8 mm vertical chimney over +X chute!)
lid_ridge_y_min = -33.0;   // Inner -30.8 mm (+2.05 mm behind L-bracket wall -28.75 mm; inset clear of 6 o'clock ear!)
lid_ridge_y_max = 5.5;     // Inner +3.3 mm  (+2.9 mm clear of tall-extender JST-PH & +3.3 mm roof margin around USB-C!)
// Left 45° DuPont ramp covers Pins 1-20 (incl. Pins 2, 6, 12 @ X=-33.4..-13.4) while leaving right +Y wall 100% vertical for vents!
lid_dupont_x_min = -39.0;  // Inner -36.8 mm (+3.4 mm past Pin 1 at -33.4 mm)
lid_dupont_x_max = -4.0;   // Inner -6.2 mm  (+7.2 mm past Pin 12 at -13.4 mm; keeps X=+2..+24 vertical for exhaust vents!)
lid_dupont_y_max = 28.0;   // Inner +25.8 mm (+3.55 mm clear of 45.0 mm bent female DuPont envelope at +22.25 mm)
lid_usbc_cx = 13.30;       // Exact WittyPi4L3V7.step J1 USB-C center X
lid_usbc_cy = -6.35;       // Exact WittyPi4L3V7.step J1 USB-C center Y (pi_pcb_y + 15.1 + 1.30)
lid_usbc_w = 17.5;         // Clears straight & 90° USB-C plug boots so 6.5 mm metal blade clicks 100% home
lid_usbc_h = 6.8;          // Slim height (halved from 13.0 mm; tight fit around standard ~6.0-6.5 mm USB-C boot!)
lid_usbc_r = 2.4;          // Crisp USB-C capsule corner radius

// Edge-On Vertical Pi Carrier Plate (V2.3 — mid-deck at Z = 24.7..27.5 mm + upright L-bracket to Z = 59.0 mm)
// Rotates Pi Zero 2 W + 12 mm GPIO extender + Witty Pi 4 L3V7 + female DuPont wires 90° onto the 65 mm GPIO edge:
//   - Stack + DuPont (45.0 mm) spans Y = -22.75..+22.25 mm inside the 65.5 mm rim (+10.5 mm spare wire room!)
//   - Board width (30.0 mm) spans Z = 29.0..59.0 mm (USB-C + LEDs face straight out +Z, +26.5 mm above rim!)
carrier_t = 2.8;           // 2.8 mm thick horizontal base deck (100% solid floor over LiPo pouch!)
pi_board_l = 65.0;         // Pi Zero 2 W / Witty Pi 4 L3V7 board length along X
pi_board_w = 30.0;         // Vertical PCB height along Z (Z_box = 29.0..59.0 mm)
pi_hole_pitch_x = 58.0;
pi_hole_pitch_y = 23.0;    // Vertical hole pitch along Z when standing edge-on
// Shifted -8.0 mm in X -> Pi spans X = -40.5..+24.5 mm (25.75 mm -X microSD/btn bay, 41.75 mm +X CSI/JST bay!)
pi_offset_x = -8.0;
pi_bottom_clear = 1.5;     // Bottom rest ledge above carrier deck (Z_box = 27.5..29.0 mm)
pi_bracket_wall_y = -28.75;// Back face of vertical wall (4.0 mm clear of -32.75 mm rim & M3x12 thumbscrew at X=0!)
pi_bracket_t = 2.8;        // 1.9 mm deep flush rear vertex-up M2 nut traps + 0.9 mm solid backing
pi_standoff_h = 3.2;       // Horizontal standoff clearing ~2.0 mm Pi underside solder tips -> Pi underside at Y = -22.75
pi_pcb_y = pi_bracket_wall_y + pi_bracket_t + pi_standoff_h; // -22.75 mm (Pi Zero 2 W PCB underside)
pi_stack_pins_h = 30.0;    // Measured Pi PCB underside -> exposed 12 mm male extender pin tips (Y = -22.75..+7.25)
pi_stack_dupont_h = 45.0;  // Measured Pi PCB underside -> bent female DuPont wire top (Y = -22.75..+22.25; +10.5 mm clear!)

// Derived stepped rim dimensions
rim_outer_x = box_outer_x - 2 * (lid_wall_t + lid_fit_gap); // 136.9 mm (±68.45 mm)
rim_outer_y = box_outer_y - 2 * (lid_wall_t + lid_fit_gap); // 69.9 mm  (±34.95 mm)
rim_wall_t = 2.2;
rim_inner_x = rim_outer_x - 2 * rim_wall_t;                 // 132.5 mm (±66.25 mm)
rim_inner_y = rim_outer_y - 2 * rim_wall_t;                 // 65.5 mm  (±32.75 mm)

/* [Fastener Dimensions — M3 Allen Bolts + Hex Nuts, M2.5 for HQ Cam, M2 for Pi/WittyPi & LED Ring] */
m3_hole_d = 3.4;       // M3 shaft clearance
m3_head_d = 6.0;       // M3 Allen (DIN 912 socket head 5.5 mm + 0.5 mm clearance)
m3_nut_af = 5.75;      // M3 hex nut across flats (DIN 934 = 5.5 mm + 0.25 mm fit)
m3_nut_snug_af = 5.65; // Snug friction fit for drop-in radial lid nuts
m3_nut_h = 2.7;        // M3 hex nut thickness (2.4 mm + 0.3 mm fit)
m25_hole_d = 2.75;     // M2.5 shaft clearance (for HQ Camera V1.0)
m2_hole_d = 2.25;      // M2 shaft clearance (for Pi Zero 2 W / Witty Pi 4 L3V7 & WCMCU-2812B-16 LED ring)
m2_nut_af = 4.3;       // M2 hex nut across flats (DIN 934 = 4.0 mm + 0.3 mm fit)
m2_nut_h = 1.9;        // M2 hex nut thickness (1.6 mm + 0.3 mm fit)

// Shared bolt coordinates
tube_bolt_x = 46.0;    // 4x M3 box-to-tube bolts (IDENTICAL to V2!)
tube_bolt_y = 24.0;
// 2x M3 right-side pi_carrier_plate posts (-X end wedge-locks under -X bevel -> saves 10 mm width & 2 bolts!)
carrier_bolt_rx = 61.5;
carrier_bolt_ry = 26.0;

$fn = 72;

// ============================================================================
// Helper Modules
// ============================================================================
module rounded_rect_prism(w, d, h, r) {
    hull() {
        for (ix = [-1, 1], iy = [-1, 1]) {
            translate([ix * (w/2 - r), iy * (d/2 - r), 0])
                cylinder(r = r, h = h);
        }
    }
}

// Rounded rectangular prism with optional 45° top edge bevel (clean exterior chamfers)
module chamfered_rounded_rect(w, d, h, r, ch_top = 0) {
    if (ch_top <= 0) {
        rounded_rect_prism(w, d, h, r);
    } else {
        union() {
            rounded_rect_prism(w, d, h - ch_top, r);
            hull() {
                translate([0, 0, h - ch_top - 0.01])
                    rounded_rect_prism(w, d, 0.01, r);
                translate([0, 0, h - 0.01])
                    rounded_rect_prism(w - 2 * ch_top, d - 2 * ch_top, 0.01, max(0.6, r - ch_top));
            }
        }
    }
}

// Rounded stadium slot extruded along Z (centered at XY=0)
module stadium_slot(w, d, h, r) {
    rounded_rect_prism(w, d, h, min(r, min(w, d) / 2 - 0.05));
}

// Hexagonal nut pocket (flat-to-flat = af; flats parallel to X axis, vertices along X)
module hex_nut_pocket(af, h) {
    cylinder(d = af / cos(30), h = h, $fn = 6);
}

// Keyhole lens opening: 37.0 mm Arducam M12 collar + back-focus clamping lug notches
// Dual notches (-X for CSI-right orientation, +Y for CSI-down orientation) stay inside 53.2 mm LED baffle!
module hq_lens_aperture(h) {
    union() {
        cylinder(d = m12_barrel_d, h = h);
        // -X clamping lug notch (when HQ Camera CSI connector faces +X toward cable bay)
        translate([-24.5, -6.5, 0])
            cube([10.5, 13.0, h]);
        // +Y clamping lug notch (if HQ Camera is mounted 90° rotated)
        translate([-6.5, 14.0, 0])
            cube([13.0, 10.5, h]);
    }
}

// ============================================================================
// PART 1: Sensus 820 Shroud Tube (85.8mm ID) + 68mm M2 LED Pocket + M3 Flange
// ============================================================================
// Prints upside-down flat on its front flange (Z=0 on Plate 1) with 0% supports!
module shroud_tube() {
    collar_od = meter_bezel_id + 2 * collar_wall_t; // 91.8 mm
    top_od = neopixel_od + 2 * 2.8 + 1.2;           // 76.0 mm (preserves 3.08 mm wall outside M2 reliefs!)
    total_h = meter_collar_h + shroud_cone_h;       // 86.0 mm
    flange_t = 5.0;                                 // Holds 2.7 mm deep rear M3 hex nut traps

    difference() {
        union() {
            // 1. Lower slip-on collar for 84.8 mm Sensus 820 white cylinder
            cylinder(d = collar_od, h = meter_collar_h);

            // 2. Local 10:30 outer reinforcement boss for the 88.4 mm white catch tab
            rotate([0, 0, 35])
                hull() {
                    translate([-8.0, meter_bezel_id/2 + 1.0, 0])
                        cube([16.0, 5.5, meter_collar_h]);
                    translate([-8.0, meter_bezel_id/2 - 1.0, 0])
                        cube([16.0, 2.0, meter_collar_h + 7.0]);
                }

            // 3. Smooth matte-black conical optical chamber (7.7° wall angle -> 0% supports)
            translate([0, 0, meter_collar_h])
                cylinder(d1 = collar_od, d2 = top_od, h = shroud_cone_h);

            // 4. Bottom 6 o'clock (-Y) M3 split cinch clamp ears with 42.5° self-supporting gusset
            for (sx = [-1, 1]) {
                hull() {
                    translate([sx * 5.25 - 4.0, -collar_od/2 - 9.0, 0])
                        cube([8.0, 12.0, meter_collar_h]);
                    translate([sx * 5.25 - 4.0, -collar_od/2 + 2.0, 0])
                        cube([8.0, 2.0, meter_collar_h + 12.0]);
                }
            }

            // 5. Front (+Z) mounting flange with 4x M3 rear hex nut traps (clear outside 76.0 mm cone)
            translate([0, 0, total_h - flange_t])
                rounded_rect_prism(108.0, 72.0, flange_t, 3.0);
        }

        // --- Subtractions ---
        // A. Sensus 820 85.8 mm ID slip bore (+1.0 mm over 84.8 mm measured barrel)
        translate([0, 0, -0.1])
            cylinder(d = meter_bezel_id, h = meter_collar_h + 0.2);

        // B. 12 o'clock (+Y) open flip-lid hinge slot (anti-rotation lock + open lid clearance)
        translate([-hinge_slot_w/2, meter_bezel_id/2 - 6.0, -0.1])
            cube([hinge_slot_w, collar_wall_t + 14.0, hinge_slot_h + 0.2]);

        // C. 10:30 (+Y/-X) 4.2 mm deep internal relief groove for 88.4 mm white catch tab
        rotate([0, 0, 35])
            translate([-6.0, meter_bezel_id/2 - 1.0, -0.1])
                cube([12.0, 5.2, meter_collar_h + 0.2]);

        // D. 6 o'clock (-Y) tension split slot + M3 Allen bolt counterbore (+X) + M3 hex nut trap (-X)
        translate([-1.25, -collar_od/2 - 11.0, -0.1])
            cube([2.5, 20.0, meter_collar_h + 14.0]);
        translate([-18.0, -collar_od/2 - 4.0, meter_collar_h * 0.5])
            rotate([0, 90, 0])
                cylinder(d = m3_hole_d, h = 36.0);
        translate([6.2, -collar_od/2 - 4.0, meter_collar_h * 0.5])
            rotate([0, 90, 0])
                cylinder(d = m3_head_d, h = 8.0);
        translate([-14.2, -collar_od/2 - 4.0, meter_collar_h * 0.5])
            rotate([0, 90, 0])
                rotate([0, 0, 30])
                    hex_nut_pocket(m3_nut_af, 8.0);

        // E. 6 o'clock (-Y) relief groove for Sensus 820 bottom lid latch tab
        translate([-bottom_latch_w/2, -meter_bezel_id/2 - 0.5, -0.1])
            cube([bottom_latch_w, 4.0, meter_collar_h + 0.2]);

        // F. Inner conical optical chamber — stops cleanly at LED pocket floor to preserve 53.2 mm baffle!
        translate([0, 0, meter_collar_h - 0.1])
            cylinder(
                d1 = meter_bezel_id,
                d2 = neopixel_od,
                h = shroud_cone_h - flange_t - neopixel_pocket_h + 0.2
            );

        // G. Annular 69.2 mm OD / 53.2 mm ID recessed pocket for 68 mm LED ring + 0.6 mm snap-in diffuser
        translate([0, 0, total_h - flange_t - neopixel_pocket_h])
            difference() {
                cylinder(d = neopixel_od, h = neopixel_pocket_h + 0.1);
                translate([0, 0, -0.1])
                    cylinder(d = neopixel_id, h = neopixel_pocket_h + 0.3);
            }

        // H. NeoPixel 3-wire pass-through slot (X = +27.5..+33.5, Y = -7..+7 mm -> aligns with DI/5V/GND/DO pads at 0°!)
        translate([27.5, -7.0, total_h - flange_t - 1.0])
            cube([6.0, 14.0, flange_t + 2.0]);

        // H2. 4x Radially slotted M2 mounting holes + screw-head reliefs + matching slotted rear M2 hex nut traps
        //     Rectangular 3/5/3/5-LED pattern at ±56.25° & ±123.75° (r = 32.425 mm -> X=±18.01, Y=±26.96 mm!).
        for (ang = neopixel_hole_angles) {
            rotate([0, 0, ang]) {
                hull() {
                    translate([neopixel_hole_bcd/2 - 0.4, 0, total_h - flange_t - 0.5])
                        cylinder(d = m2_hole_d, h = flange_t + 1.0, $fn = 24);
                    translate([neopixel_hole_bcd/2 + 0.4, 0, total_h - flange_t - 0.5])
                        cylinder(d = m2_hole_d, h = flange_t + 1.0, $fn = 24);
                }
                translate([neopixel_hole_bcd/2, 0, total_h - flange_t - neopixel_pocket_h - 0.1])
                    cylinder(d = 5.0, h = neopixel_pocket_h + 0.2, $fn = 24);
                hull() {
                    translate([neopixel_hole_bcd/2 - 0.35, 0, total_h - m2_nut_h])
                        hex_nut_pocket(m2_nut_af, m2_nut_h + 0.2);
                    translate([neopixel_hole_bcd/2 + 0.35, 0, total_h - m2_nut_h])
                        hex_nut_pocket(m2_nut_af, m2_nut_h + 0.2);
                }
            }
        }

        // H3. 4x HQ Camera underside M2.5 screw-head/nut clearance recesses on Z = total_h mating face!
        //     Accepts ANY M2.5 head (pan Ø5 mm, DIN 912 Allen 2.5 mm tall, or hex nut) while keeping
        //     electronics_box's 2.6 mm floor 100% solid and flush! (6.6 mm solid baffle wall behind recess.)
        for (ix = [-1, 1], iy = [-1, 1]) {
            translate([ix * (hq_cam_hole_pitch/2), iy * (hq_cam_hole_pitch/2), total_h - 2.8])
                cylinder(d = 5.6, h = 3.0, $fn = 24);
        }

        // I. Central 37.0 mm Arducam M12 collar + clamping lug keyhole aperture
        translate([0, 0, total_h - flange_t - neopixel_pocket_h - 1.0])
            hq_lens_aperture(h = flange_t + neopixel_pocket_h + 2.0);

        // J. 4x M3 bolt holes + rear-facing captive M3 hex nut traps (face UP on Plate 1 -> 0% overhangs!)
        for (ix = [-1, 1], iy = [-1, 1]) {
            translate([ix * tube_bolt_x, iy * tube_bolt_y, total_h - flange_t - 0.5])
                cylinder(d = m3_hole_d, h = flange_t + 1.0);
            translate([ix * tube_bolt_x, iy * tube_bolt_y, total_h - flange_t - 0.1])
                hex_nut_pocket(m3_nut_af, m3_nut_h + 0.1);
        }
    }

    // K. 4x Support-free snap-in diffuser retention nubs at 0°/90°/180°/270° (0.40 mm 45° ramp -> 68.4 mm ID)
    //    Rigid 68.0 mm LED PCB passes freely (+0.4 mm clear), then flexible 68.8 mm diffuser_ring clicks behind!
    for (ang = [0, 90, 180, 270]) {
        rotate([0, 0, ang])
            hull() {
                translate([neopixel_od/2 - 0.05, -2.5, total_h - flange_t - neopixel_pocket_h - 0.40])
                    cube([0.5, 5.0, 0.85]);
                translate([neopixel_od/2 - 0.40, -2.0, total_h - flange_t - neopixel_pocket_h])
                    cube([0.5, 4.0, 0.15]);
            }
    }
}

// ============================================================================
// PART 2: Compact 3-Tier Low-Rim Electronics Box (142 x 75 x 34.0 mm)
// ============================================================================
// Prints completely flat on its bottom floor at Z=0 with 0% supports!
// Snug 115.5 x 64.4 x 12.2 mm LiPo bay eliminates rattle while keeping ~1.2 mm
// safe thermal/swelling allowance. All exterior walls are 100% closed & smooth.
module electronics_box() {
    hq_standoff_h = 4.5;
    inner_x = box_outer_x - 2 * wall_t;                           // 136.8 mm (±68.4 mm)
    inner_y = box_outer_y - 2 * wall_t;                           // 69.8 mm  (±34.9 mm)
    rib_h = batt_floor_z - floor_t + 0.1;                         // 10.0 mm  (Z = 2.5..12.5 mm)
    ear_outer_y = box_outer_y/2 + lid_ear_protrude;               // 41.5 mm
    ear_rim_y = ear_outer_y - (lid_wall_t + lid_fit_gap);         // 38.95 mm
    ear_outer_x = box_outer_x/2 + lid_ear_protrude;               // 75.0 mm (150 mm across 3 & 9 o'clock ears!)
    ear_rim_x = ear_outer_x - (lid_wall_t + lid_fit_gap);         // 72.45 mm
    ear_rim_w = lid_ear_w - 2 * (lid_wall_t + lid_fit_gap);       // 10.9 mm boss width

    difference() {
        union() {
            // 1. Hollowed main shell + 4x radial thumbscrew ears (12, 6, 3 & 9 o'clock) + 45° ramp + stepped rim
            difference() {
                union() {
                    // Lower full-width body (Z = 0..24.7 mm)
                    rounded_rect_prism(box_outer_x, box_outer_y, carrier_z, 3.0);
                    // Local external lower ears at 12 & 6 o'clock (±Y) AND 3 & 9 o'clock (±X)
                    rounded_rect_prism(lid_ear_w, ear_outer_y * 2, carrier_z, 2.5);
                    rounded_rect_prism(ear_outer_x * 2, lid_ear_w, carrier_z, 2.5);
                    // Upper stepped overlap rim (Z = 24.7..34.0 mm -> flush with electronics_lid!)
                    translate([0, 0, carrier_z - 0.1])
                        rounded_rect_prism(rim_outer_x, rim_outer_y, box_rim_z - carrier_z + 0.1, 2.2);
                    // Upper stepped radial M3 thumbscrew bosses at 12 & 6 o'clock (Y = ±32.75..±38.95 mm -> 6.2 mm thick!)
                    translate([0, 0, carrier_z - 0.1])
                        rounded_rect_prism(ear_rim_w, ear_rim_y * 2, box_rim_z - carrier_z + 0.1, 1.8);
                    // Upper stepped radial M3 thumbscrew bosses at 3 & 9 o'clock (X = ±66.25..±72.45 mm -> 6.2 mm thick!)
                    translate([0, 0, carrier_z - 0.1])
                        rounded_rect_prism(ear_rim_x * 2, ear_rim_w, box_rim_z - carrier_z + 0.1, 1.8);
                }

                // Main lower interior (Z = 2.6..22.5 mm)
                translate([0, 0, floor_t])
                    rounded_rect_prism(inner_x, inner_y, carrier_z - floor_t - 2.1, 2.0);

                // 45° self-supporting internal transition ramp (Z = 22.5..24.7 mm, 2.15 mm inward)
                hull() {
                    translate([0, 0, carrier_z - 2.2])
                        rounded_rect_prism(inner_x, inner_y, 0.1, 2.0);
                    translate([0, 0, carrier_z + 0.05])
                        rounded_rect_prism(rim_inner_x, rim_inner_y, 0.1, 1.6);
                }

                // Upper stepped rim interior (Z = 24.7..35.0 mm — leaves 65.5 mm clear drop-in width!)
                translate([0, 0, carrier_z])
                    rounded_rect_prism(rim_inner_x, rim_inner_y, box_rim_z - carrier_z + 1.0, 1.6);
            }

            // 2. Tier 1: 4x M2.5 standoffs for HQ Camera V1.0 (30 x 30 mm, od=5.0 mm clears 37 mm bore)
            for (ix = [-1, 1], iy = [-1, 1]) {
                translate([ix * (hq_cam_hole_pitch/2), iy * (hq_cam_hole_pitch/2), floor_t - 0.1])
                    cylinder(d = 5.0, h = hq_standoff_h + 0.1);
            }

            // 3. Tier 2 Battery Support Ribs (Z = 2.6..12.5 mm — 100% clear of HQ Cam, 4x floor bolts, CSI & LEDs!)
            //    a) 3x Left ribs (X = -60..-23 mm, Y = -15, 0, +15 mm)
            for (ry = [-15.0, 0.0, 15.0]) {
                translate([-60.0, ry - 1.5, floor_t - 0.1])
                    cube([37.0, 3.0, rib_h]);
            }
            //    b) 2x Top & bottom center ribs (X = -38..+38 mm, Y = ±24.0 mm)
            for (sy = [-1, 1]) {
                translate([-38.0, sy * 24.0 - 1.5, floor_t - 0.1])
                    cube([76.0, 3.0, rib_h]);
            }
            //    c) 2x Right support ribs (X = +24..+50 mm, Y = ±14.0 mm -> leaves 25 mm center CSI/LED channel!)
            for (sy = [-1, 1]) {
                translate([24.0, sy * 14.0 - 1.5, floor_t - 0.1])
                    cube([26.0, 3.0, rib_h]);
            }

            // 4. Snug Battery XY Locator Guides (115.5 x 64.4 mm bay for ~113-114 x 62-63 mm LiPo!)
            //    a) -X flat end-stop & 2.25 mm carrier resting shelf (X = -68.4..-63.5 mm, Y = -20..+20 mm)
            translate([-inner_x/2 - 0.1, -20.0, floor_t - 0.1])
                cube([inner_x/2 - 63.5 + 0.1, 40.0, carrier_z - floor_t + 0.1]);
            //    b) 2x Right-end battery stop posts (X = +52.0..+54.5, Y = ±15..±20.5 mm -> 6.9 mm clear of +46,±24 bolts!)
            for (sy = [-1, 1]) {
                translate([52.0, sy > 0 ? 15.0 : -20.5, floor_t - 0.1])
                    cube([2.5, 5.5, carrier_z - 1.2 - floor_t + 0.1]);
            }
            //    c) 2x Top & bottom LiPo side guides (inner Y = ±32.2 mm -> 64.4 mm snug bay!)
            for (sy = [-1, 1]) {
                translate([-34.0, sy > 0 ? 32.2 : -inner_y/2 - 0.1, floor_t - 0.1])
                    cube([68.0, inner_y/2 - 32.2 + 0.1, carrier_z - 2.2 - floor_t + 0.1]);
            }

            // 5. -X Self-Supporting 45° Wedge-Lock Catch (Z = 28.15..34.0 mm) trapping pi_carrier_plate's -X nose!
            //    0.65 mm vertical tilt-in clearance (+0.47 mm margin at 5° tilt; avoids tangent to Z=28.10 M3 bore!)
            hull() {
                translate([-rim_inner_x/2 - 0.2, -16.0, carrier_z + carrier_t + 0.65])
                    cube([0.4, 32.0, 0.1]);
                translate([-rim_inner_x/2 - 0.2, -16.0, carrier_z + carrier_t + 2.85])
                    cube([2.4, 32.0, 0.1]);
            }
            translate([-rim_inner_x/2 - 0.2, -16.0, carrier_z + carrier_t + 2.85])
                cube([2.4, 32.0, box_rim_z - (carrier_z + carrier_t + 2.85)]);

            // 6. 2x Right-Side Internal M3 Carrier Posts supporting pi_carrier_plate at Z = 24.7 mm
            //    (X = +56.5..+68.5 mm, Y = ±21..±31 mm -> leaves 42 mm wide-open center CSI & wire bay!)
            for (sy = [-1, 1]) {
                translate([56.5, sy * carrier_bolt_ry - 5.0, floor_t - 0.1])
                    cube([inner_x/2 - 56.5 + 0.1, 10.0, carrier_z - floor_t + 0.1]);
            }
        }

        // --- Subtractions ---
        // A. Bottom M12 lens + clamping lug keyhole aperture matching shroud_tube
        translate([0, 0, -0.1])
            hq_lens_aperture(h = floor_t + 0.5);

        // B. NeoPixel 3-wire pass-through slot matching shroud_tube (X = +27.5..+33.5, Y = -7..+7 mm)
        translate([27.5, -7.0, -0.1])
            cube([6.0, 14.0, floor_t + 1.0]);

        // B2. 4x Underside M2 bolt-tip relief pockets (1.6 mm deep in 2.6 mm floor -> accepts M2 x 6 or M2 x 8 mm!)
        for (ang = neopixel_hole_angles) {
            rotate([0, 0, ang])
                translate([neopixel_hole_bcd/2, 0, -0.1])
                    cylinder(d = 4.2, h = 1.7, $fn = 24);
        }

        // C. 4x M3 box-to-tube floor bolt holes (IDENTICAL to V2 -> fits Plate 1 shroud_tube!)
        for (ix = [-1, 1], iy = [-1, 1]) {
            translate([ix * tube_bolt_x, iy * tube_bolt_y, -0.1])
                cylinder(d = m3_hole_d, h = floor_t + 0.5);
        }

        // D. 4x HQ Camera M2.5 through-holes (full 2.6 mm solid floor! Screw heads/nuts recess into shroud_tube H3!)
        for (ix = [-1, 1], iy = [-1, 1]) {
            translate([ix * (hq_cam_hole_pitch/2), iy * (hq_cam_hole_pitch/2), -0.1])
                cylinder(d = m25_hole_d, h = floor_t + hq_standoff_h + 0.5);
        }

        // E. 2x Right-Side M3 carrier bolt holes + inward-facing captive M3 hex nut slots
        for (sy = [-1, 1]) {
            translate([carrier_bolt_rx, sy * carrier_bolt_ry, carrier_z - 12.0])
                cylinder(d = m3_hole_d, h = 13.0);
            translate([
                carrier_bolt_rx - m3_nut_af/2,
                sy > 0 ? carrier_bolt_ry - 5.2 : -carrier_bolt_ry - m3_nut_af/2,
                carrier_z - 4.3 - m3_nut_h
            ])
                cube([m3_nut_af, 5.2 + m3_nut_af/2, m3_nut_h]);
        }

        // F. 4x Radial M3 lid thumbscrew holes + top-entry captive M3 hex nut slots (Z = 29.8 mm)
        //    1) 12 & 6 o'clock (±Y, X = 0): Boss thickness = 6.2 mm (2.0 mm outer, 2.7 mm nut slot, 1.5 mm inner)
        for (sy = [-1, 1]) {
            translate([0, sy > 0 ? rim_inner_y/2 - 0.5 : -ear_rim_y - 0.5, lid_screw_z])
                rotate([-90, 0, 0])
                    cylinder(d = m3_hole_d, h = ear_rim_y - rim_inner_y/2 + 1.0);
            translate([
                -m3_nut_snug_af/2,
                sy > 0 ? rim_inner_y/2 + 1.5 : -(rim_inner_y/2 + 1.5 + m3_nut_h),
                lid_screw_z - m3_nut_snug_af/2
            ])
                cube([m3_nut_snug_af, m3_nut_h, box_rim_z - (lid_screw_z - m3_nut_snug_af/2) + 0.5]);
        }
        //    2) 3 & 9 o'clock (±X, Y = 0): Boss thickness = 6.2 mm (2.0 mm outer, 2.7 mm nut slot, 1.5 mm inner)
        //       On -X, bore clears through the 2.2 mm wedge-lock catch (leaving 14.3 mm solid wedge catch on each side!)
        for (sx = [-1, 1]) {
            translate([sx > 0 ? rim_inner_x/2 - 0.5 : -ear_rim_x - 0.5, 0, lid_screw_z])
                rotate([0, 90, 0])
                    cylinder(d = m3_hole_d, h = ear_rim_x - rim_inner_x/2 + (sx < 0 ? 3.5 : 1.0));
            translate([
                sx > 0 ? rim_inner_x/2 + 1.5 : -(rim_inner_x/2 + 1.5 + m3_nut_h),
                -m3_nut_snug_af/2,
                lid_screw_z - m3_nut_snug_af/2
            ])
                cube([m3_nut_h, m3_nut_snug_af, box_rim_z - (lid_screw_z - m3_nut_snug_af/2) + 0.5]);
        }
    }
}

// ============================================================================
// PART 3: Edge-On Vertical Pi Carrier Plate (Wedge-Locks -X, Bolts 2x M3 +X!)
// ============================================================================
// Prints completely flat on its underside at Z=0 with 0% supports!
// Locks under -X rim bevel and bolts down on +X with 2x M3.
// Mounts Pi Zero 2 W vertically (GPIO edge DOWN at Z_local = 4.3 mm, USB-C UP
// at Z_local = 34.3 mm -> Z_box = 59.0 mm) with 4x horizontal M2 standoffs
// (solid lower piers + 45° upper gussets, vertex-up rear M2 hex nut traps),
// 2x rear stiffening ribs (leaving a 12 mm center gap at X=0 for the 6 o'clock
// M3x12 lid thumbscrew!), and 2x flat 1.5 mm Witty Pi corner landing pads that
// transfer downward USB-C charging plug-in force straight into the deck!
module pi_carrier_plate() {
    plate_w = rim_inner_x - 1.0; // 131.5 mm (±65.75 mm -> 0.5 mm per-side drop-in clearance)
    plate_d = rim_inner_y - 1.0; // 64.5 mm  (±32.25 mm)
    // -X wedge-lock tongue & dual corner battery cable bays:
    //   - Center tongue (Y = -18..+18 mm, 36 mm wide) keeps 100% of the -X wedge-lock (Y = ±16 mm)
    //     and rests on the -X shelf (Y = ±20 mm).
    //   - Full-width deck starts at X = -43.0 mm (2.5 mm solid margin left of the vertical wall at
    //     X = -40.5..+24.5 mm) while preserving dual 22.75 x 14.25 mm open -X corner bays!
    tongue_half_y = 18.0;
    neg_x_bay_end = -43.0;
    corner_fillet_r = 3.0;
    outer_r = 1.6;
    main_w = plate_w/2 - neg_x_bay_end;
    main_cx = (neg_x_bay_end + plate_w/2) / 2;
    tongue_right_x = neg_x_bay_end + 4.0;
    tongue_w = tongue_right_x - (-plate_w/2);
    tongue_cx = (-plate_w/2 + tongue_right_x) / 2;

    // Vertical L-bracket derived coordinates (local Z=0 is plate underside -> Z_box = 24.7 mm)
    wall_back_y = pi_bracket_wall_y;                      // -28.75 mm (4.0 mm clear of -32.75 mm rim!)
    wall_front_y = wall_back_y + pi_bracket_t;            // -25.95 mm
    pi_x_min = pi_offset_x - pi_board_l/2;                // -40.50 mm
    pi_x_max = pi_offset_x + pi_board_l/2;                // +24.50 mm
    pi_z_bot = carrier_t + pi_bottom_clear;               // 4.30 mm  (Z_box = 29.0 mm)
    pi_z_mid = pi_z_bot + pi_board_w/2;                   // 19.30 mm (Z_box = 44.0 mm)
    pi_z_top = pi_z_bot + pi_board_w;                     // 34.30 mm (Z_box = 59.0 mm)
    wall_corner_r = 2.0;                                  // Cleanly wraps Ø6.0 mm top standoffs with zero corner step

    difference() {
        union() {
            // 1. Flat structural mid-deck plate (2.8 mm thick) with -X wedge tongue + dual -X corner bays
            //    100% smooth solid underside — zero metal or hardware ever touches the LiPo pouch!
            linear_extrude(height = carrier_t) {
                // Main full-width deck (X = -43.0..+65.75, Y = -32.25..+32.25)
                translate([main_cx, 0])
                    offset(r = outer_r)
                        square([main_w - 2 * outer_r, plate_d - 2 * outer_r], center = true);
                // -X center wedge-lock tongue (X = -65.75..-39.0, Y = -18.0..+18.0)
                translate([tongue_cx, 0])
                    offset(r = outer_r)
                        square([tongue_w - 2 * outer_r, tongue_half_y * 2 - 2 * outer_r], center = true);
                // Smooth R = 3.0 mm concave fillets at (-43.0, ±18.0) -> zero stress riser / cable chafe
                for (sy = [-1, 1]) {
                    difference() {
                        translate([neg_x_bay_end - corner_fillet_r, sy > 0 ? tongue_half_y - 0.5 : -tongue_half_y - corner_fillet_r])
                            square([corner_fillet_r + 1.0, corner_fillet_r + 0.5]);
                        translate([neg_x_bay_end - corner_fillet_r, sy * (tongue_half_y + corner_fillet_r)])
                            circle(r = corner_fillet_r);
                    }
                }
            }

            // 2. Upright Pi Zero 2 W mounting wall (65.0 x 31.5 x 2.8 mm, Z_local = 2.8..34.3 mm)
            //    Rounded R=3 mm top corners match Pi Zero 2 W; flat bottom fuses seamlessly into deck!
            hull() {
                translate([pi_x_min, wall_back_y, carrier_t - 0.1])
                    cube([pi_board_l, pi_bracket_t, 1.0]);
                for (ix = [-1, 1]) {
                    translate([pi_offset_x + ix * (pi_board_l/2 - wall_corner_r), wall_back_y, pi_z_top - wall_corner_r])
                        rotate([-90, 0, 0])
                            cylinder(r = wall_corner_r, h = pi_bracket_t);
                }
            }

            // 3. Rear stiffening ribs & split 45° base fillets (Y = -31.75..-28.75 mm -> 0.5 mm inside plate edge!)
            //    Leaves X = -6..+6 mm completely clear for the 6 o'clock M3x12 radial thumbscrew at X=0,
            //    and keeps X = -37 & +21 mm rear M2 hex nut pockets 100% open and unobstructed!
            for (rx = [-31.5, 12.5]) {
                hull() {
                    translate([rx, wall_back_y - 3.0, carrier_t - 0.1])
                        cube([3.0, 3.1, 0.2]);
                    translate([rx, wall_back_y - 0.1, carrier_t - 0.1])
                        cube([3.0, 0.2, 16.5]);
                }
            }
            for (seg = [[-33.0, -6.0], [6.0, 17.0]]) {
                hull() {
                    translate([seg[0], wall_back_y - 3.0, carrier_t - 0.1])
                        cube([seg[1] - seg[0], 3.1, 0.2]);
                    translate([seg[0], wall_back_y - 0.1, carrier_t + 3.0])
                        cube([seg[1] - seg[0], 0.2, 0.2]);
                }
            }

            // 4. 4x Horizontal Ø6.0 x 3.2 mm M2 Standoffs (100% support-free!)
            //    - Bottom 2x (Z_local = 7.8 mm): solid vertical piers standing straight on deck (0° overhang!)
            //      located at X = -37 & +21 mm (completely outside 40-pin GPIO solder tips at X = -33.4..+17.4!).
            //    - Top 2x (Z_local = 30.8 mm): exact 45° underside support prism tapering back into the wall!
            for (ix = [-1, 1], iz = [-1, 1]) {
                hx = pi_offset_x + ix * (pi_hole_pitch_x/2);
                hz = pi_z_mid + iz * (pi_hole_pitch_y/2);
                if (iz < 0) {
                    // Bottom standoff: vertical pier to carrier deck + circular top boss (0% overhang!)
                    translate([hx - 3.0, wall_front_y - 0.1, carrier_t - 0.1])
                        cube([6.0, pi_standoff_h + 0.1, hz - carrier_t + 0.1]);
                    translate([hx, wall_front_y - 0.1, hz])
                        rotate([-90, 0, 0])
                            cylinder(d = 6.0, h = pi_standoff_h + 0.1);
                } else {
                    // Top standoff: Ø6.0 boss + exact 45° underside gusset back to wall (0% supports!)
                    hull() {
                        translate([hx, wall_front_y + pi_standoff_h - 0.2, hz])
                            rotate([-90, 0, 0])
                                cylinder(d = 6.0, h = 0.2);
                        translate([hx, wall_front_y - 0.1, hz])
                            rotate([-90, 0, 0])
                                cylinder(d = 6.0, h = 0.2);
                        translate([hx - 2.4, wall_front_y - 0.1, hz - 3.0 - pi_standoff_h])
                            cube([4.8, 0.2, 0.2]);
                    }
                }
            }

            // 5. 2x Flat Witty Pi 4 L3V7 Bottom PCB Corner Landing Pads (Z_local = 2.8..4.3 mm -> 1.5 mm tall!)
            //    Positioned under Witty Pi's bare outer corners (X = -37 & +21 mm, outside 40-pin header!)
            //    spanning Y = pi_pcb_y + 10.0..18.5 mm (8.5 mm wide pad catches Witty Pi regardless of exact
            //    extender seating height!) — transfers downward USB-C charging plug-in load into the deck!
            for (ix = [-1, 1]) {
                px = pi_offset_x + ix * (pi_hole_pitch_x/2);
                translate([px - 3.0, pi_pcb_y + 10.0, carrier_t - 0.1])
                    cube([6.0, 8.5, pi_bottom_clear + 0.1]);
            }
        }

        // A. Wide +X U-shaped open cable bay (X = +38..+67, Y = -19..+19 mm -> 28 x 38 mm chute!)
        //    Cleanly passes 150 mm CSI ribbon sweep, 3x NeoPixel DuPont wires, and +X LiPo JST-PH 2.0 lead!
        translate([38.0, -19.0, -0.5])
            cube([30.0, 38.0, carrier_t + 1.0]);

        // B. 2x M3 right-side mounting holes matching electronics_box carrier posts
        for (sy = [-1, 1]) {
            translate([carrier_bolt_rx, sy * carrier_bolt_ry, -0.5])
                cylinder(d = m3_hole_d, h = carrier_t + 1.0);
        }

        // C. 4x Horizontal Pi Zero 2 W M2 through-holes + 1.9 mm deep flush rear vertex-up M2 hex nut traps!
        //    Pointed hex vertices face ±Z (60° roof -> 0% supports!). Fasten Pi Zero 2 W first with
        //    4x M2 x 8 mm (or M2 x 10 mm) screws into rear hex nuts, then press extender + Witty Pi on!
        for (ix = [-1, 1], iz = [-1, 1]) {
            hx = pi_offset_x + ix * (pi_hole_pitch_x/2);
            hz = pi_z_mid + iz * (pi_hole_pitch_y/2);
            translate([hx, wall_back_y - 0.5, hz])
                rotate([-90, 0, 0])
                    cylinder(d = m2_hole_d, h = pi_bracket_t + pi_standoff_h + 1.0, $fn = 24);
            translate([hx, wall_back_y - 0.1, hz])
                rotate([-90, 0, 0])
                    rotate([0, 0, 30])
                        hex_nut_pocket(m2_nut_af, m2_nut_h + 0.1);
        }
    }
}

// ============================================================================
// PART 4A & 4B: 0%-Support 2-Piece Snap-Together 2A-Stepped Cover (Drop-In!)
// ============================================================================
// 100% support-free drop-in replacement for the V2.3 full-height bucket lid —
// reuses existing electronics_box, pi_carrier_plate, 2x knurled M3 thumbscrews,
// and all wiring untouched while cutting lid volume by ~40%!
//
// Shared helper: exact 45° beveled profile of the T-shaped Pi ridge + DuPont
// neck window (convex union of ridge & DuPont rectangles -> crisp 45° faces!).
module _hood_neck_prism(expand, z0, h) {
    ridge_w = lid_ridge_x_max - lid_ridge_x_min;        // 95.5 mm
    ridge_d = lid_ridge_y_max - lid_ridge_y_min;        // 38.5 mm
    ridge_cx = (lid_ridge_x_min + lid_ridge_x_max) / 2; // +2.25 mm
    ridge_cy = (lid_ridge_y_min + lid_ridge_y_max) / 2; // -13.75 mm

    dup_y_min = lid_ridge_y_max - 5.0;                  // +0.5 mm (overlaps cleanly into Pi ridge)
    dup_w = lid_dupont_x_max - lid_dupont_x_min;        // 35.0 mm
    dup_d = lid_dupont_y_max - dup_y_min;               // 27.5 mm
    dup_cx = (lid_dupont_x_min + lid_dupont_x_max) / 2; // -21.5 mm
    dup_cy = (dup_y_min + lid_dupont_y_max) / 2;        // +14.25 mm

    translate([ridge_cx, ridge_cy, z0])
        rounded_rect_prism(ridge_w + 2 * expand, ridge_d + 2 * expand, h, max(1.0, 3.0 + expand));
    translate([dup_cx, dup_cy, z0])
        rounded_rect_prism(dup_w + 2 * expand, dup_d + 2 * expand, h, max(1.0, 2.5 + expand));
}

// Exact 45° conical bevel transition between expand_bot (at z0) and expand_top (at z0 + h)
module _hood_neck_bevel(expand_bot, expand_top, z0, h) {
    ridge_w = lid_ridge_x_max - lid_ridge_x_min;
    ridge_d = lid_ridge_y_max - lid_ridge_y_min;
    ridge_cx = (lid_ridge_x_min + lid_ridge_x_max) / 2;
    ridge_cy = (lid_ridge_y_min + lid_ridge_y_max) / 2;

    dup_y_min = lid_ridge_y_max - 5.0;
    dup_w = lid_dupont_x_max - lid_dupont_x_min;
    dup_d = lid_dupont_y_max - dup_y_min;
    dup_cx = (lid_dupont_x_min + lid_dupont_x_max) / 2;
    dup_cy = (dup_y_min + lid_dupont_y_max) / 2;

    hull() {
        translate([ridge_cx, ridge_cy, z0])
            rounded_rect_prism(ridge_w + 2 * expand_bot, ridge_d + 2 * expand_bot, 0.02, max(1.0, 3.0 + expand_bot));
        translate([ridge_cx, ridge_cy, z0 + h - 0.02])
            rounded_rect_prism(ridge_w + 2 * expand_top, ridge_d + 2 * expand_top, 0.02, max(1.0, 3.0 + expand_top));
    }
    hull() {
        translate([dup_cx, dup_cy, z0])
            rounded_rect_prism(dup_w + 2 * expand_bot, dup_d + 2 * expand_bot, 0.02, max(1.0, 2.5 + expand_bot));
        translate([dup_cx, dup_cy, z0 + h - 0.02])
            rounded_rect_prism(dup_w + 2 * expand_top, dup_d + 2 * expand_top, 0.02, max(1.0, 2.5 + expand_top));
    }
}

// PART 4A: Low-Profile Base Rim Frame (150 x 83 x 14.0 mm — 0% SUPPORTS!)
// Prints upside-down flat on its Z_lid = 14.0 mm top deck face at Z_print = 0.
// Every internal & external angle is <= 45° (zero supports anywhere!).
module lid_base_frame() {
    cavity_x = box_outer_x - 2 * lid_wall_t;                      // 137.6 mm (+0.35 mm/side over 136.9 rim)
    cavity_y = box_outer_y - 2 * lid_wall_t;                      // 70.6 mm  (+0.35 mm/side over 69.9 rim)
    ear_outer_y = box_outer_y/2 + lid_ear_protrude;               // 41.5 mm
    ear_cav_y = ear_outer_y - lid_wall_t;                         // 39.3 mm  (+0.35 mm over 38.95 ear rim)
    ear_outer_x = box_outer_x/2 + lid_ear_protrude;               // 75.0 mm (150 mm across ±X ears!)
    ear_cav_x = ear_outer_x - lid_wall_t;                         // 72.8 mm  (+0.35 mm over 72.45 ear rim)
    ear_cav_w = lid_ear_w - 2 * lid_wall_t;                       // 11.6 mm  (+0.35 mm/side over 10.9 ear rim)
    hole_z_local = lid_screw_z - carrier_z;                       // 5.1 mm up from skirt bottom
    deck_bot_z = lid_base_h - lid_base_deck_t;                    // 11.6 mm (Z_box = 36.3 mm -> +2.3 mm clear of rim!)
    seat_bot_z = lid_base_h - lid_hood_seat_bevel;                // 12.6 mm (1.4 mm 45° funnel seat + 1.0 mm throat!)

    difference() {
        union() {
            // 1. Low-profile outer skirt & flat wing deck (142 x 75 x 14.0 mm; crisp 1.0 mm 45° edge bevel)
            chamfered_rounded_rect(box_outer_x, box_outer_y, lid_base_h, 3.0, ch_top = 1.0);
            // 2. Local 12 & 6 o'clock (±Y) AND 3 & 9 o'clock (±X) thumbscrew ears — STOP cleanly at lid_base_h!
            chamfered_rounded_rect(lid_ear_w, ear_outer_y * 2, lid_base_h, 2.5, ch_top = 1.0);
            chamfered_rounded_rect(ear_outer_x * 2, lid_ear_w, lid_base_h, 2.5, ch_top = 1.0);
        }

        // A. Base skirt cavity clearing existing 9.3 mm box rim & exposed 40-pin male tips (ceiling Z_lid = 11.6 mm)
        translate([0, 0, -0.1])
            rounded_rect_prism(cavity_x, cavity_y, deck_bot_z + 0.1, 2.2);

        // B. Local ear skirt pockets clearing all 4x 9.3 mm radial M3 nut bosses (Z_lid = 0..10.2 mm -> 3.8 mm cap!)
        translate([0, 0, -0.1])
            rounded_rect_prism(ear_cav_w, ear_cav_y * 2, (box_rim_z - carrier_z) + 1.0, 1.8);
        translate([0, 0, -0.1])
            rounded_rect_prism(ear_cav_x * 2, ear_cav_w, (box_rim_z - carrier_z) + 1.0, 1.8);

        // C. Straight vertical snap-locking throat through lower 1.0 mm of deck (Z_lid = 11.4..12.65 mm)
        _hood_neck_prism(lid_hood_fit_gap, deck_bot_z - 0.2, seat_bot_z - deck_bot_z + 0.25);

        // D. Matching 45° chamfered load-bearing funnel seat (Z_lid = 12.6..14.05 mm; prints 45° inward = 0% supports!)
        _hood_neck_bevel(lid_hood_fit_gap, lid_hood_fit_gap + lid_hood_seat_bevel + 0.05, seat_bot_z, lid_hood_seat_bevel + 0.05);

        // E. 4x Radial M3 thumbscrew clearance holes at 12 & 6 o'clock (±Y) and 3 & 9 o'clock (±X) at Z_lid = 5.1 mm
        translate([0, -ear_outer_y - 1.0, hole_z_local])
            rotate([-90, 0, 0])
                cylinder(d = m3_hole_d, h = ear_outer_y * 2 + 2.0);
        translate([-ear_outer_x - 1.0, 0, hole_z_local])
            rotate([0, 90, 0])
                cylinder(d = m3_hole_d, h = ear_outer_x * 2 + 2.0);
    }
}

// 0%-support elastic cantilever snap-fit barb protruding outward in +X from a vertical wall at X = 0
// (Z_lid coordinate frame: root near Z = 18.0 mm, locking barb ledge at Z = 11.45 mm under deck_bot_z = 11.6 mm,
//  45° top barb flare -> 0% supports upside-down, 28° gentle lead-in ramp to tip_z!)
module _snap_clip_barb(clip_w, barb_out, deck_bot_z, tip_z) {
    // Profile in X-Z plane (X=0 is wall outer face, X>0 protrudes outward; extruded along Y by clip_w)
    // Print orientation is upside-down (-Z_lid = +Z_print):
    //   - Z_lid = deck_bot_z - 0.15 -> deck_bot_z - 0.15 - barb_out : exact 45° outward flare (0% supports!)
    //   - 0.35 mm flat land -> smooth lead-in ramp tapering back to X = -0.35 at tip_z
    z_ledge = deck_bot_z - 0.15;
    z_peak_hi = z_ledge - barb_out;
    z_peak_lo = max(tip_z + 0.7, z_peak_hi - 0.35);
    rotate([90, 0, 0])
        linear_extrude(height = clip_w, center = true)
            polygon([
                [-1.3, deck_bot_z + 0.8],
                [ 0.0, deck_bot_z + 0.8],
                [ 0.0, z_ledge],
                [ barb_out, z_peak_hi],
                [ barb_out, z_peak_lo],
                [-0.25, tip_z],
                [-1.3, tip_z]
            ]);
}

// PART 4B: Compact Pi/Witty/CSI Ridge Hood w/ 45° DuPont Ramp & Snap Clips (0% SUPPORTS!)
// Prints upside-down flat on its rear USB-C roof (Z_lid = 39.2 mm -> Z_print = 0).
// Drops into lid_base_frame's 45° seat from +Z and snaps behind the underside of the 2.4 mm deck!
module lid_pi_hood() {
    ridge_w = lid_ridge_x_max - lid_ridge_x_min;        // 95.5 mm
    ridge_d = lid_ridge_y_max - lid_ridge_y_min;        // 38.5 mm
    ridge_cx = (lid_ridge_x_min + lid_ridge_x_max) / 2; // +2.25 mm
    ridge_cy = (lid_ridge_y_min + lid_ridge_y_max) / 2; // -13.75 mm

    dup_y_min = lid_ridge_y_max - 5.0;                  // +0.5 mm
    dup_w = lid_dupont_x_max - lid_dupont_x_min;        // 35.0 mm
    dup_d = lid_dupont_y_max - dup_y_min;               // 27.5 mm
    dup_cx = (lid_dupont_x_min + lid_dupont_x_max) / 2; // -21.5 mm
    dup_cy = (dup_y_min + lid_dupont_y_max) / 2;        // +14.25 mm

    deck_bot_z = lid_base_h - lid_base_deck_t;          // 11.6 mm
    seat_bot_z = lid_base_h - lid_hood_seat_bevel;      // 12.6 mm
    collar_top_z = lid_base_h + lid_hood_seat_bevel;    // 15.4 mm
    ramp_top_z = lid_total_h - 1.2;                     // 38.0 mm (right below 1.2 mm roof chamfer)
    ramp_bot_z = ramp_top_z - (lid_dupont_y_max - lid_ridge_y_max); // 15.5 mm -> exact 45.0° slope!

    // 5x Rim-free snap-clip locations [x, y, rot_z_deg, clip_w, barb_out, tip_z]:
    //   - 4x full-flex clips on wide-open vertical walls (tip_z = 8.8 mm, +6.0 mm above pi_carrier_plate)
    //   - 1x short-tip clip on -Y wall (tip_z = 9.75 mm, +0.45 mm clear ABOVE 9.3 mm box rim!)
    snap_clips = [
        [lid_ridge_x_min, -20.0, 180, 8.0, 0.70, 8.8],  // -X Pi ridge wall (below K1 button)
        [lid_ridge_x_max, -22.0,   0, 8.0, 0.70, 8.8],  // +X Pi ridge wall (beside +X chute)
        [ 36.0, lid_ridge_y_max,  90, 8.0, 0.70, 8.8],  // +Y vertical Pi wall (right of vents)
        [lid_dupont_x_min, 16.5, 180, 8.0, 0.70, 8.8],  // -X vertical DuPont ramp side wall
        [-22.0, lid_ridge_y_min, -90, 8.0, 0.55, 9.75], // -Y Pi ridge wall left (clears 9.3 mm box rim!)
        [ 28.0, lid_ridge_y_min, -90, 8.0, 0.55, 9.75]  // -Y Pi ridge wall right (clears 9.3 mm box rim!)
    ];

    difference() {
        union() {
            // 1. Main Pi/Witty/CSI vertical ridge (95.5 x 38.5 mm, Z_lid = 15.4..39.2 mm; 1.2 mm 45° roof bevel)
            translate([ridge_cx, ridge_cy, collar_top_z - 0.1])
                chamfered_rounded_rect(ridge_w, ridge_d, lid_total_h - (collar_top_z - 0.1), 3.0, ch_top = 1.2);

            // 2. Left 45° DuPont clearance wedge (X = -39.0..-4.0, Y = +0.5..+28.0, exact 45.0° slope -> 0% supports!)
            hull() {
                translate([dup_cx, lid_ridge_y_max - 2.5, ramp_top_z - 0.1])
                    rounded_rect_prism(dup_w, 5.0, 0.1, 2.5);
                translate([dup_cx, dup_cy, ramp_bot_z])
                    rounded_rect_prism(dup_w, dup_d, 0.1, 2.5);
            }
            translate([dup_cx, dup_cy, collar_top_z - 0.1])
                rounded_rect_prism(dup_w, dup_d, ramp_bot_z - collar_top_z + 0.15, 2.5);

            // 3. Double-45° perimeter load-bearing seating collar (0% supports upside-down!)
            //    a) Upper 45° flare outward (Z_lid = 15.4 -> 14.0 mm, expand 0 -> +1.4 mm)
            _hood_neck_bevel(lid_hood_seat_bevel, 0.0, lid_base_h, lid_hood_seat_bevel);
            //    b) Lower 45° seating taper inward (Z_lid = 14.0 -> 12.6 mm, nests into lid_base_frame's 45° funnel!)
            _hood_neck_bevel(0.0, lid_hood_seat_bevel, seat_bot_z, lid_hood_seat_bevel);
            //    c) Straight 1.0 mm vertical locking throat (Z_lid = 11.6..12.6 mm)
            _hood_neck_prism(0.0, deck_bot_z, seat_bot_z - deck_bot_z + 0.05);

            // 4. 6x Integral 0%-support elastic cantilever snap-fit clips around all 4 sides
            for (c = snap_clips) {
                translate([c[0], c[1], 0])
                    rotate([0, 0, c[2]])
                        _snap_clip_barb(c[3], c[4], deck_bot_z, c[5]);
            }
        }

        // --- Interior Cavities (contiguous, <= 45° everywhere -> 0% supports!) ---
        // A. Main Pi/Witty/CSI cavity (ceiling Z_lid = 37.0 -> Z_box = 61.7 mm; +1.8 mm over USB-C, +1.2 mm over HDMI!)
        translate([ridge_cx, ridge_cy, deck_bot_z - 4.0])
            rounded_rect_prism(ridge_w - 2 * lid_wall_t, ridge_d - 2 * lid_wall_t, (lid_total_h - lid_roof_t) - (deck_bot_z - 4.0), 2.0);

        // B. Left 45° DuPont ramp interior cavity (parallel 45° ceiling -> +4.85 mm clear over bent DuPont wires!)
        //    Merges cleanly into Pi ridge cavity with zero internal divider wall!
        hull() {
            translate([dup_cx, lid_ridge_y_max - 2.5, ramp_top_z - 3.1])
                rounded_rect_prism(dup_w - 2 * lid_wall_t, 5.0, 0.1, 1.6);
            translate([dup_cx, dup_cy, ramp_bot_z - 3.1])
                rounded_rect_prism(dup_w - 2 * lid_wall_t, dup_d - 2 * lid_wall_t, 0.1, 1.6);
        }
        translate([dup_cx, dup_cy, deck_bot_z - 4.0])
            rounded_rect_prism(dup_w - 2 * lid_wall_t, dup_d - 2 * lid_wall_t, (ramp_bot_z - 3.0) - (deck_bot_z - 4.0), 1.6);

        // C. Side relief slots flanking each snap-clip cantilever (1.0 mm wide up to Z_lid = 16.8 mm -> 6.15 mm elastic lever arm!)
        for (c = snap_clips) {
            translate([c[0], c[1], 0])
                rotate([0, 0, c[2]])
                    for (sy = [-1, 1]) {
                        translate([-lid_wall_t - 0.5, sy * (c[3]/2 + 0.5), deck_bot_z - 4.0])
                            cube([lid_wall_t + lid_hood_seat_bevel + 1.5, 1.0, 16.8 - (deck_bot_z - 4.0)]);
                    }
        }

        // --- External Charging, Button & Thermal Vent Features ---
        // D. Exposed slim rear (+Z) USB-C stadium cutout (17.5 x 6.8 mm @ X=+13.30, Y=-6.35) + 1.0 mm outer lead-in chamfer
        translate([lid_usbc_cx, lid_usbc_cy, lid_total_h - lid_roof_t - 0.5])
            stadium_slot(lid_usbc_w, lid_usbc_h, lid_roof_t + 1.0, lid_usbc_r);
        hull() {
            translate([lid_usbc_cx, lid_usbc_cy, lid_total_h - 1.0])
                stadium_slot(lid_usbc_w, lid_usbc_h, 0.05, lid_usbc_r);
            translate([lid_usbc_cx, lid_usbc_cy, lid_total_h + 0.05])
                stadium_slot(lid_usbc_w + 2.0, lid_usbc_h + 2.0, 0.05, lid_usbc_r + 1.0);
        }

        // E. Left (-X) tactile push-button access slot aligned with Witty Pi K1 (Z_box = 44.2 -> Z_lid = 19.5 mm)
        translate([lid_ridge_x_min - 0.5, lid_usbc_cy, 44.2 - carrier_z])
            rotate([0, 90, 0])
                stadium_slot(4.0, 7.5, lid_wall_t + 1.2, 2.0);

        // F. Passive TP4056 Chimney Cooling Vents (1.0-1.5 W linear heat from U5 @ X=+9.6, Z_box=38 mm)
        //    1) Bottom (-Y) intake slots (drip-proof 6 o'clock flank, Z_lid = 19.0..33.0 mm -> 0% overhangs!)
        for (vx = [-2.0, 3.5, 9.0, 14.5, 20.0]) {
            translate([vx, lid_ridge_y_min - 0.5, 26.0])
                rotate([-90, 0, 0])
                    stadium_slot(2.4, 14.0, lid_wall_t + 1.2, 1.2);
        }
        //    2) Top (+Y) vertical exhaust & charge-LED view slots (X = +2..+24 mm, completely clear of left DuPont ramp!)
        for (vx = [2.0, 7.5, 13.0, 18.5, 24.0]) {
            translate([vx, lid_ridge_y_max - lid_wall_t - 0.6, 26.0])
                rotate([-90, 0, 0])
                    stadium_slot(2.4, 14.0, lid_wall_t + 1.2, 1.2);
        }
    }
}

// Assembled 2-piece lid convenience wrapper (for assembled / exploded previews)
module electronics_lid() {
    lid_base_frame();
    lid_pi_hood();
}

// ============================================================================
// PART 4C: Pinch-Release Snap-In USB-C Dust Plug (Prints On-Side, 0% Sup!)
// ============================================================================
// Drop-in compliant arch pinch-clip for the existing 17.5 x 6.8 mm USB-C roof
// cutout (no lid reprint needed!). Prints on its flat -Y edge (X-Z flex plane
// flat on the bed) so filament perimeters run continuously along the spring
// arms -> ~0.7% peak strain (zero layer-delamination risk!).
//   - Push straight in to click both ±X barbs (0.65 mm positive hook) behind
//     the 2.2 mm roof inner face; outer stop shoulders seat flush on the roof.
//   - Pinch the ribbed ±X grip pads together to retract both barbs & remove.
//   - Stops at Z_in = 4.10 mm (Z_box = 59.8 mm -> +0.8 mm above Witty Pi PCB,
//     and legs stay at |X| >= 6.3 mm -> +1.8 mm clear of J1 USB-C at ±4.47 mm).
module _usbc_dust_plug_installed() {
    // Installed frame: X = slot width (±8.75), Y = slot height (±3.40),
    // Z = 0 at lid outer roof face (+Z goes INSIDE lid, -Z goes OUTSIDE lid).
    plug_half_y = 3.10;   // 6.20 mm height (0.30 mm/side slip clearance in 6.80 mm slot)
    x_base      = 7.30;   // Outer X at |Y| = 3.10 mm (clears r=2.4 stadium corner 7.51 mm)
    x_shank_in  = 6.30;   // Inner shank face (1.00 mm solid wall flat on bed; 1.60 mm flex gap)
    x_shank_out = 8.40;   // Outer shank face (0.35 mm/side slip clearance inside ±8.75 mm bore)
    x_barb_out  = 9.40;   // Positive snap barb (+0.65 mm engagement behind ±8.75 mm roof wall!)
    x_flange    = 10.60;  // Outer roof stop shoulder (+0.85 mm past ±9.75 mm outer chamfer!)
    x_flex_in   = 7.35;   // Upper flex arm inner face
    x_flex_out  = 8.55;   // Upper flex arm outer face (1.20 mm = 3x 0.4 mm walls)
    z_arch_top  = -7.65;  // Outer bridge face (sticks 7.65 mm out from lid roof)
    z_arch_bot  = -6.40;  // Arch thickness = 1.25 mm
    z_flange_hi = -1.50;  // Stop shoulder height
    z_ledge     = 2.35;   // 2.20 mm roof + 0.15 mm positive snap clearance
    z_barb_hi   = 2.48;   // Crisp ~83° retaining hook
    z_barb_lo   = 2.85;   // 0.37 mm barb peak flat
    z_tip       = 4.10;   // Lead-in tip (Z_box = 59.8 mm -> +0.8 mm above Witty Pi PCB!)
    core_half_x = 4.70;   // Center dust-seal core (stops at Z = 1.80 -> +2.2 mm above J1 USB-C!)
    spine_hw    = 1.80;   // Center spine width = 3.60 mm

    // 2D X-Z compliant arch pinch-clip profile (2D X -> X, 2D Y -> Z_in)
    module _plug_profile_2d() {
        union() {
            // 1. Top arch bridge (exact 1.25 mm thickness: z_arch_top..z_arch_bot, R=1.2 mm outer corners!)
            intersection() {
                hull() {
                    for (sx = [-1, 1])
                        translate([sx * (x_flex_out - 1.2), z_arch_top + 1.2])
                            circle(r = 1.2, $fn = 24);
                    translate([0, z_arch_bot])
                        square([x_flex_out * 2, 0.2], center = true);
                }
                translate([0, (z_arch_top + z_arch_bot) / 2])
                    square([x_flex_out * 2 + 1.0, z_arch_bot - z_arch_top], center = true);
            }
            // Central spine connecting arch to dust-seal core
            translate([-spine_hw, z_arch_bot - 0.1])
                square([spine_hw * 2, -z_arch_bot - 1.4]);
            // Fillets at arch-to-spine & arch-to-leg inner corners (eliminate stress risers!)
            for (sx = [-1, 1]) {
                // Spine-to-arch fillet (R = 1.0 mm)
                difference() {
                    translate([sx > 0 ? spine_hw - 0.1 : -spine_hw - 1.0, z_arch_bot - 0.05])
                        square([1.1, 1.05]);
                    translate([sx * (spine_hw + 1.0), z_arch_bot + 1.0])
                        circle(r = 1.0, $fn = 24);
                }
                // Leg-to-arch inner fillet (R = 1.0 mm)
                difference() {
                    translate([sx > 0 ? x_flex_in - 1.0 : -x_flex_in - 0.1, z_arch_bot - 0.05])
                        square([1.1, 1.05]);
                    translate([sx * (x_flex_in - 1.0), z_arch_bot + 1.0])
                        circle(r = 1.0, $fn = 24);
                }
            }
            // Central dust-seal core (9.4 mm wide, Z_in = -1.60..+1.80 mm, chamfered inner corners)
            polygon([
                [-core_half_x, -1.60],
                [ core_half_x, -1.60],
                [ core_half_x,  1.30],
                [ core_half_x - 0.50, 1.80],
                [-core_half_x + 0.50, 1.80],
                [-core_half_x,  1.30]
            ]);

            // 2. Symmetric ±X compliant spring legs, tactile pinch ridges, stop shoulders & snap barbs
            for (sx = [-1, 1]) {
                scale([sx, 1]) {
                    polygon([
                        [x_flex_in,  z_arch_bot - 0.05],
                        [x_flex_out, z_arch_bot - 0.05],
                        [x_flex_out, z_flange_hi],
                        [x_flange,  -0.75],
                        [x_flange,   0.00],
                        [x_shank_out, 0.00],
                        [x_shank_out, z_ledge],
                        [x_barb_out,  z_barb_hi],
                        [x_barb_out,  z_barb_lo],
                        [7.80,        z_tip],
                        [x_shank_in,  z_tip],
                        [x_shank_in,  0.00],
                        [x_flex_in,   z_flange_hi]
                    ]);
                    // 3x Tactile finger-pinch grip ridges on outer flex arm
                    for (rz = [-5.3, -4.0, -2.7]) {
                        polygon([
                            [x_flex_out - 0.05, rz - 0.45],
                            [x_flex_out + 0.60, rz],
                            [x_flex_out - 0.05, rz + 0.45]
                        ]);
                    }
                }
            }
        }
    }

    // Extrude 2D X-Z profile along Y (-plug_half_y..+plug_half_y) and clip ONLY the inside-hole
    // portion (Z_in > 0) with a 45.0° X-Y prism matching lid_pi_hood's r=2.4 mm stadium corners!
    intersection() {
        rotate([90, 0, 0])
            linear_extrude(height = plug_half_y * 2, center = true)
                _plug_profile_2d();

        union() {
            // Outside-lid half (Z_in <= 0): full 6.20 mm flat height across entire width
            translate([0, 0, -10.0])
                cube([30.0, plug_half_y * 2 + 1.0, 20.0], center = true);
            // Inside-lid half (Z_in > 0): exact 45.0° Y-beveled envelope clearing r=2.4 stadium corners
            //   (|X| = 7.30 mm at |Y| = 3.10 -> |X| = 9.40 mm at |Y| <= 1.00 mm => exact 45.0° overhang!)
            translate([0, 0, -0.001])
                linear_extrude(height = z_tip + 1.0)
                    polygon([
                        [-x_base,      -plug_half_y],
                        [ x_base,      -plug_half_y],
                        [ x_barb_out,  -(plug_half_y - (x_barb_out - x_base))],
                        [ x_barb_out,   (plug_half_y - (x_barb_out - x_base))],
                        [ x_base,       plug_half_y],
                        [-x_base,       plug_half_y],
                        [-x_barb_out,   (plug_half_y - (x_barb_out - x_base))],
                        [-x_barb_out,  -(plug_half_y - (x_barb_out - x_base))]
                    ]);
        }
    }
}

module usbc_dust_plug() {
    // Oriented flat on its -Y edge (X-Z flex plane on Z_print = 0, centered in XY -> 0% supports!)
    // Footprint: 21.2 x 11.75 x 6.20 mm
    translate([0, 1.775, 3.10])
        rotate([-90, 0, 0])
            _usbc_dust_plug_installed();
}

// ============================================================================
// PART 5: Press-Fit Knurled M3 Thumbscrew Knob (for DIN 912 M3 Allen Bolts)
// ============================================================================
module thumbscrew_knob() {
    knob_d = 15.0;
    knob_h = 5.0;
    base_t = 1.2;

    union() {
        difference() {
            cylinder(d = knob_d, h = knob_h);

            // 12x Ergonomic perimeter finger flutes
            for (i = [0 : 11]) {
                rotate([0, 0, i * 30])
                    translate([knob_d/2 + 0.5, 0, -0.1])
                        cylinder(d = 2.6, h = knob_h + 0.2, $fn = 24);
            }

            // M3 shaft clearance through base
            translate([0, 0, -0.1])
                cylinder(d = m3_hole_d, h = knob_h + 0.2);

            // Socket-head bore (5.75 mm ID; crush ribs added inside below)
            translate([0, 0, base_t])
                cylinder(d = 5.75, h = knob_h - base_t + 0.2);
        }

        // 6x Internal crush ribs gripping a 5.5 mm knurled DIN 912 M3 Allen head (5.24 mm grip circle!)
        for (i = [0 : 5]) {
            rotate([0, 0, i * 60])
                translate([2.62, -0.35, base_t])
                    cube([0.50, 0.70, knob_h - base_t - 0.5]);
        }
    }
}

module thumbscrew_knobs_set() {
    // 5x knobs: 4x for electronics_lid (12, 6, 3 & 9 o'clock) + 1x optional for 6 o'clock meter clamp!
    for (i = [-2 : 2]) {
        translate([0, i * 17.2, 0])
            thumbscrew_knob();
    }
}

// ============================================================================
// PART 6: 0.6 mm Translucent Diffuser Ring (68.8 mm OD / 53.6 mm ID — Snap-In!)
// ============================================================================
module diffuser_ring() {
    difference() {
        cylinder(d = neopixel_od - 0.4, h = 0.6); // 68.8 mm OD -> 0.2 mm snap over 68.4 mm nubs!
        translate([0, 0, -0.1])
            cylinder(d = neopixel_id + 0.4, h = 0.8);
    }
}

// ============================================================================
// Print Plates & Assembly Dispatcher (100% Support-Free, Fits 180 x 180 mm+!)
// ============================================================================
total_shroud_h = meter_collar_h + shroud_cone_h; // 86.0 mm

module plate_1_black_shroud() {
    // PLATE 1 (Matte Black Filament): shroud_tube flipped flat on front flange at Z=0
    translate([0, 0, total_shroud_h])
        rotate([180, 0, 0])
            shroud_tube();
}

module plate_2_box_and_carrier() {
    // PLATE 2 (PETG/PLA): Compact 150 x 160 mm footprint (fits EVERY 180 x 180 mm+ bed with generous margin!)
    //   1. electronics_box  (150 x 83 x 34.0 mm incl. 4x radial ears) — flat on floor at Z=0
    //   2. pi_carrier_plate (131.5 x 64.5 x 34.3 mm) — flat on underside at Z=0 (0% supports!)
    translate([0, 39, 0])
        electronics_box();

    translate([0, -47, 0])
        pi_carrier_plate();
}

module plate_2b_lid() {
    // PLATE 2B (PETG recommended; 100% 0% SUPPORTS! Compact 150 x 157 mm footprint — fits 180 x 180 mm+ beds!):
    //   1. lid_base_frame  (150 x 83 x 14.0 mm incl. 4x radial ears) — upside-down flat on Z_lid=14.0 deck at Z=0
    //   2. lid_pi_hood     (98.3 x 63.8 x 30.4 mm) — upside-down flat on rear USB-C roof at Z=0
    //   3. usbc_dust_plug  (21.2 x 11.75 x 6.2 mm) — optional pinch-release snap-in dust clip on-side at Z=0
    translate([0, 42, lid_base_h])
        rotate([180, 0, 0])
            lid_base_frame();

    translate([-16, -44, lid_total_h])
        rotate([180, 0, 0])
            lid_pi_hood();

    translate([54, -44, 0])
        usbc_dust_plug();
}

module plate_3_white_diffuser() {
    // PLATE 3 (White / Natural Filament): 0.6 mm diffuser ring flat on Z=0
    diffuser_ring();
}

// Reusable ghost reference model of the edge-on Pi Zero 2 W + 12 mm GPIO extender +
// Witty Pi 4 L3V7 + 30 mm exposed male pins + 45 mm bent DuPont wire envelope!
module ghost_edge_on_pi_stack() {
    pi_z0 = pi_bottom_clear; // local above carrier deck top (4.3 mm above carrier underside)
    // 1. Raspberry Pi Zero 2 W PCB (green, 65 x 1.5 x 30 mm) — Y = pi_pcb_y .. +1.5
    color("#16a34a")
        translate([pi_offset_x - pi_board_l/2, pi_pcb_y, pi_z0])
            cube([pi_board_l, 1.5, pi_board_w]);
    // 2. 12 mm GPIO stacking extender black body between Pi & Witty Pi (50.8 x 12.0 x 5.0 mm)
    color("#111827")
        translate([pi_offset_x - 25.4, pi_pcb_y + 1.5, pi_z0 + 1.0])
            cube([50.8, 12.0, 5.0]);
    // 3. Witty Pi 4 L3V7 PCB (dark slate/black, 65 x 1.6 x 30 mm) — Y = pi_pcb_y + 13.5 .. +15.1
    color("#1e293b")
        translate([pi_offset_x - pi_board_l/2, pi_pcb_y + 13.5, pi_z0])
            cube([pi_board_l, 1.6, pi_board_w]);
    // 4. Witty Pi pass-through header plastic + exposed gold male pins reaching 30.0 mm from Pi underside
    color("#111827")
        translate([pi_offset_x - 25.4, pi_pcb_y + 15.1, pi_z0 + 1.0])
            cube([50.8, 5.0, 5.0]);
    color("#eab308")
        translate([pi_offset_x - 25.4, pi_pcb_y + 20.1, pi_z0 + 1.5])
            cube([50.8, pi_stack_pins_h - 20.1, 4.0]);
    // 5. Witty Pi J1 USB-C charging port (exact UUGear WittyPi4L3V7.step: X_box=+13.30 ±4.47, Z_box=53.0..59.9)
    color("#94a3b8")
        translate([pi_offset_x + pi_board_l/2 - 11.20 - 4.47, pi_pcb_y + 15.1 - 0.53, pi_z0 + 24.0])
            cube([8.94, 3.71, 6.90]);
    // 6. Witty Pi P6 white JST-PH 2.0 battery socket (exact STEP: X_box=+21.14, Z_box=48.10 ±4.5, pointing +X)
    color("#f8fafc")
        translate([pi_offset_x + pi_board_l/2 - 6.0, pi_pcb_y + 15.1, pi_z0 + 19.10 - 3.75])
            cube([8.0, 5.55, 7.5]);
    // 6b. Witty Pi K1 right-angle push button (exact STEP: X_box=-40.92, Z_box=44.20) & D4/D5 Blue/Green charge LEDs
    color("#e2e8f0")
        translate([pi_offset_x - pi_board_l/2 - 0.45, pi_pcb_y + 15.1, pi_z0 + 15.20 - 2.0])
            cube([3.5, 1.8, 4.0]);
    color("#3b82f6")
        translate([pi_offset_x + pi_board_l/2 - 1.75 - 0.6, pi_pcb_y + 15.1, pi_z0 + 21.05 - 1.0])
            cube([1.2, 0.9, 2.0]);
    color("#22c55e")
        translate([pi_offset_x + pi_board_l/2 - 1.75 - 0.6, pi_pcb_y + 15.1, pi_z0 + 9.35 - 1.0])
            cube([1.2, 0.9, 2.0]);
    // 7. Translucent amber clearance envelope for plugged-in female DuPont housings + bent wires (45.0 mm!)
    color("#f59e0b", 0.40)
        translate([pi_offset_x - 25.4, pi_pcb_y + pi_stack_pins_h, pi_z0 + 1.0])
            cube([20.0, pi_stack_dupont_h - pi_stack_pins_h, 8.0]);
}

if (render_part == "assembled") {
    // True wall-mounted preview: +Z points out from wall, +Y is up (12 o'clock)
    color("#262626") shroud_tube();
    color("#334155") translate([0, 0, total_shroud_h]) electronics_box();
    color("#64748b") translate([0, 0, total_shroud_h + carrier_z]) pi_carrier_plate();
    color("#475569", 0.85) translate([0, 0, total_shroud_h + carrier_z]) electronics_lid();
    color("#f59e0b") for (sy = [-1, 1]) {
        translate([0, sy * (box_outer_y/2 + lid_ear_protrude), total_shroud_h + lid_screw_z])
            rotate([sy > 0 ? -90 : 90, 0, 0])
                thumbscrew_knob();
    }
    color("#f59e0b") for (sx = [-1, 1]) {
        translate([sx * (box_outer_x/2 + lid_ear_protrude), 0, total_shroud_h + lid_screw_z])
            rotate([0, sx > 0 ? 90 : -90, 0])
                thumbscrew_knob();
    }
    color("#ffffff", 0.80) translate([0, 0, total_shroud_h - 5.0 - neopixel_pocket_h + 0.3]) diffuser_ring();

} else if (render_part == "assembled_open") {
    // Charging & clearance preview: lid pulled off (+Z) showing edge-on Pi/Witty + USB-C facing +Z
    // and full 45.0 mm DuPont envelope cleanly inside rim with +10.5 mm spare wire room!
    color("#262626") shroud_tube();
    color("#334155") translate([0, 0, total_shroud_h]) electronics_box();
    color("#10b981", 0.75) translate([-5.75, 0, total_shroud_h + batt_floor_z + 5.5])
        cube([113.0, 62.0, 11.0], center = true); // 10,000 mAh LiPo snugly locked below carrier!
    color("#64748b") translate([0, 0, total_shroud_h + carrier_z]) pi_carrier_plate();
    translate([0, 0, total_shroud_h + carrier_z + carrier_t])
        ghost_edge_on_pi_stack();
    color("#475569", 0.40) translate([0, 0, total_shroud_h + carrier_z + 64.0]) electronics_lid();

} else if (render_part == "exploded") {
    // Full exploded assembly view (+Z points up from Sensus 820 meter toward back lid)
    // 1. Diffuser ring & 16-LED NeoPixel ring (shown below shroud collar — mount inside shroud ceiling)
    color("#e2e8f0") translate([0, 0, -56]) diffuser_ring();
    color("#1e293b") translate([0, 0, -32])
        difference() {
            cylinder(d = 68.0, h = 3.5);
            translate([0, 0, -0.5]) cylinder(d = 54.0, h = 4.5);
        }
    color("#facc15") for (i = [0 : 15]) {
        rotate([0, 0, i * 22.5])
            translate([30.5, 0, -31.8])
                cube([3.5, 3.5, 2.0], center = true);
    }

    // 2. Matte-black Sensus 820 shroud tube
    color("#262626") shroud_tube();

    // 3. Compact 3-tier electronics box
    box_z = total_shroud_h + 26;
    color("#334155") translate([0, 0, box_z]) electronics_box();

    // 4. Tier 1 ghost: Raspberry Pi HQ Camera V1.0 + Arducam M12 lens (CSI facing +X)
    cam_z = box_z + 62;
    color("#15803d") translate([0, 0, cam_z]) cube([38.0, 38.0, 1.6], center = true);
    color("#0f172a") translate([0, 0, cam_z - 14.0]) cylinder(d = 34.0, h = 14.0);
    color("#d97706") translate([19.0, 0, cam_z + 1.5]) cube([4.0, 22.0, 2.5], center = true);

    // 5. Tier 2 ghost: 3.7V 10,000 mAh LiPo battery (JST lead exiting +X)
    lipo_z = box_z + 92;
    color("#cbd5e1") translate([-5.75, 0, lipo_z]) cube([113.0, 62.0, 11.0], center = true);
    color("#eab308") translate([51.5, 0, lipo_z]) cube([3.0, 58.0, 10.5], center = true);

    // 6. Edge-on vertical Pi carrier plate (4x M2 on upright wall, 2x M3 on +X)
    plate_z = box_z + 124;
    color("#64748b") translate([0, 0, plate_z]) pi_carrier_plate();

    // 7. Tier 3 ghost: Edge-on Pi Zero 2 W + 12 mm GPIO extender + Witty Pi 4 L3V7 + DuPont envelope
    pi_z = box_z + 178;
    translate([0, 0, pi_z])
        ghost_edge_on_pi_stack();

    // 8. 0%-support 2-piece stepped electronics lid + 4x knurled M3 thumbscrews (12, 6, 3 & 9 o'clock)
    lid_z = box_z + 236;
    color("#475569") translate([0, 0, lid_z]) electronics_lid();
    color("#f59e0b") for (sy = [-1, 1]) {
        translate([0, sy * (box_outer_y/2 + lid_ear_protrude + 10.0), lid_z + (lid_screw_z - carrier_z)])
            rotate([sy > 0 ? -90 : 90, 0, 0])
                thumbscrew_knob();
    }
    color("#f59e0b") for (sx = [-1, 1]) {
        translate([sx * (box_outer_x/2 + lid_ear_protrude + 10.0), 0, lid_z + (lid_screw_z - carrier_z)])
            rotate([0, sx > 0 ? 90 : -90, 0])
                thumbscrew_knob();
    }

} else if (render_part == "plate_1_black_shroud" || render_part == "shroud_tube") {
    plate_1_black_shroud();
} else if (render_part == "plate_2_box_and_carrier") {
    plate_2_box_and_carrier();
} else if (render_part == "plate_2b_lid") {
    plate_2b_lid();
} else if (render_part == "electronics_lid") {
    // 0%-support printable 2-piece lid pair (lid_base_frame + lid_pi_hood flat on Z=0)
    translate([0, 42, lid_base_h])
        rotate([180, 0, 0])
            lid_base_frame();
    translate([-16, -44, lid_total_h])
        rotate([180, 0, 0])
            lid_pi_hood();
} else if (render_part == "lid_base_frame") {
    translate([0, 0, lid_base_h])
        rotate([180, 0, 0])
            lid_base_frame();
} else if (render_part == "lid_pi_hood") {
    translate([0, 0, lid_total_h])
        rotate([180, 0, 0])
            lid_pi_hood();
} else if (render_part == "usbc_dust_plug") {
    usbc_dust_plug();
} else if (render_part == "plate_3_white_diffuser" || render_part == "diffuser_ring") {
    plate_3_white_diffuser();
} else if (render_part == "electronics_box") {
    electronics_box();
} else if (render_part == "pi_carrier_plate") {
    pi_carrier_plate();
} else if (render_part == "thumbscrew_knobs") {
    thumbscrew_knobs_set();
}
