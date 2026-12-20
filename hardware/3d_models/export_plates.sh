#!/usr/bin/env bash
# Exports the ready-to-print build plates and individual part STL files using OpenSCAD
# (uses local OpenSCAD if installed, or falls back automatically to Docker openscad/openscad:bookworm).
set -euo pipefail

cd "$(dirname "$0")"
mkdir -p stl_output

run_openscad() {
  if [ -n "${OPENSCAD_BIN:-}" ]; then
    "${OPENSCAD_BIN}" "$@"
  else
    docker run --rm \
      -v "$(pwd):/openscad" \
      -w /openscad \
      -u "$(id -u):$(id -g)" \
      "${OPENSCAD_DOCKER_IMAGE:-openscad/openscad:bookworm}" \
      openscad "$@"
  fi
}

OPENSCAD_BIN="${OPENSCAD_BIN:-}"
if [ -n "${OPENSCAD_BIN}" ] && ! command -v "${OPENSCAD_BIN}" >/dev/null 2>&1; then
  OPENSCAD_BIN=""
fi

if [ -z "${OPENSCAD_BIN}" ]; then
  if command -v openscad >/dev/null 2>&1; then
    OPENSCAD_BIN="$(command -v openscad)"
  elif [ -x "/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD" ]; then
    OPENSCAD_BIN="/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD"
  elif command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
    echo "Local OpenSCAD not found; using Docker image ${OPENSCAD_DOCKER_IMAGE:-openscad/openscad:bookworm}..."
  else
    echo "Error: OpenSCAD binary not found and Docker daemon is not running."
    echo ""
    echo "Choose either option (Homebrew disabled the openscad cask due to macOS Gatekeeper):"
    echo "  Option 1 (Easiest with Docker): Start Docker Desktop / OrbStack / Colima and re-run ./export_plates.sh"
    echo "  Option 2 (Native macOS app):    Download the .dmg from https://openscad.org/downloads.html,"
    echo "                                  drag OpenSCAD.app to /Applications, then re-run ./export_plates.sh"
    exit 1
  fi
fi

echo "=== Exporting 4 Support-Free Build Plates (0% Supports; Fits 180 x 180 mm+) ==="
run_openscad -o "stl_output/plate_1_matte_black_shroud.stl" "plates/plate_1_matte_black_shroud.scad"
echo "  -> stl_output/plate_1_matte_black_shroud.stl"
run_openscad -o "stl_output/plate_2_structural_mount_and_box.stl" "plates/plate_2_structural_mount_and_box.scad"
echo "  -> stl_output/plate_2_structural_mount_and_box.stl"
run_openscad -o "stl_output/plate_2b_electronics_lid.stl" "plates/plate_2b_electronics_lid.scad"
echo "  -> stl_output/plate_2b_electronics_lid.stl"
run_openscad -o "stl_output/plate_3_white_diffuser_ring.stl" "plates/plate_3_white_diffuser_ring.scad"
echo "  -> stl_output/plate_3_white_diffuser_ring.stl"

echo "=== Exporting Individual Parts (Compact Edge-On 3-Tier + 0%-Support 2-Piece Stepped Lid) ==="
PARTS=(
  shroud_tube
  electronics_box
  pi_carrier_plate
  electronics_lid
  lid_base_frame
  lid_pi_hood
  usbc_dust_plug
  thumbscrew_knobs
  diffuser_ring
)

for part in "${PARTS[@]}"; do
  run_openscad -o "stl_output/${part}.stl" -D "render_part=\"${part}\"" "sensus820_aquatrack_mount.scad"
  echo "  -> stl_output/${part}.stl"
done

echo "All build plates and part STLs exported to hardware/3d_models/stl_output/"
