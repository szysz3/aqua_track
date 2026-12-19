"""
Deterministic pure-Pillow red-pointer geometry detector for Sensus 820 water meters.

Vision LLMs excel at 5-digit roller OCR (`digital_m3`) and glare/condensation semantics,
while small ~40 px analog pointer orientations are a known weak spot for ViT patch grids.
This module locates the three Sensus 820 red analog pointers (`x0,1`, `x0,01`, `x0,001`)
via translation- and tilt-invariant triangle matching, computes exact mechanical pivot
centers (Chamfer distance peak with interior hole-fill), measures sharp tip angles to
~1-4 deg precision, and validates 10:1 mechanical Vernier phase lock.
"""

from collections import deque
from dataclasses import dataclass
import io
import logging
import math
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageFilter

logger = logging.getLogger(__name__)

# Nominal Sensus 820 inter-dial leg angles (degrees in image coordinates: +x right, +y down)
NOMINAL_ANGLE_12_DEG = 105.4  # x0,1 -> x0,01
NOMINAL_ANGLE_23_DEG = 159.2  # x0,01 -> x0,001
NOMINAL_DIFF_DEG = NOMINAL_ANGLE_23_DEG - NOMINAL_ANGLE_12_DEG  # 53.8 deg

MIN_TIP_ELONGATION = 1.25
MIN_TIP_COHERENCE = 0.90
MAX_CV_VERNIER_ERR = 0.28


def _circ_dist_10(a: float, b: float) -> float:
    diff = abs((a - b) % 10.0)
    return min(diff, 10.0 - diff)


def _signed_angle_diff_deg(angle_deg: float, ref_deg: float) -> float:
    """Returns shortest signed angular delta in [-180.0, 180.0)."""
    return ((angle_deg - ref_deg + 180.0) % 360.0) - 180.0


@dataclass
class DialMeasurement:
    pos: float
    angle_deg: float
    elongation: float
    coherence: float
    valid: bool
    pivot_norm: Tuple[float, float]


@dataclass
class CVPointerResult:
    dial_01: DialMeasurement
    dial_001: DialMeasurement
    dial_0001: DialMeasurement
    pointer_01: int
    pointer_001: int
    pointer_0001: Optional[int]
    err_01: float
    err_001: Optional[float]
    tilt_deg: float
    gear_locked: bool
    two_dial_locked: bool

    def to_summary_dict(self, status: str) -> Dict[str, Any]:
        return {
            "status": status,
            "gear_locked": self.gear_locked,
            "two_dial_locked": self.two_dial_locked,
            "pointer_01": self.pointer_01,
            "pointer_001": self.pointer_001,
            "pointer_0001": self.pointer_0001,
            "dial_01_pos": round(self.dial_01.pos, 2),
            "dial_001_pos": round(self.dial_001.pos, 2),
            "dial_0001_pos": round(self.dial_0001.pos, 2) if self.dial_0001.valid else None,
            "err_01": round(self.err_01, 3),
            "err_001": round(self.err_001, 3) if self.err_001 is not None else None,
            "tilt_deg": round(self.tilt_deg, 2),
        }


def _find_coarse_red_blobs(
    img: Image.Image, work_size: int = 256
) -> List[Tuple[float, float, float]]:
    """Finds compact red blobs on a 256x256 downsampled copy; excludes noise and modulator bowtie."""
    small = img.resize((work_size, work_size), Image.Resampling.BILINEAR)
    spx = small.load()
    mask = bytearray(work_size * work_size)
    for y in range(work_size):
        row_off = y * work_size
        for x in range(work_size):
            r, g, b = spx[x, y]
            mx_gb = g if g >= b else b
            if r > 70 and (r - mx_gb) > 34 and r > g * 1.28 and r > b * 1.22:
                mask[row_off + x] = 1

    visited = bytearray(work_size * work_size)
    blobs: List[Tuple[float, float, float]] = []
    total_px = float(work_size * work_size)

    for y in range(work_size):
        for x in range(work_size):
            idx = y * work_size + x
            if not mask[idx] or visited[idx]:
                continue
            q = deque([(x, y)])
            visited[idx] = 1
            sum_x = 0
            sum_y = 0
            count = 0
            while q:
                cx, cy = q.popleft()
                sum_x += cx
                sum_y += cy
                count += 1
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < work_size and 0 <= ny < work_size:
                        nidx = ny * work_size + nx
                        if mask[nidx] and not visited[nidx]:
                            visited[nidx] = 1
                            q.append((nx, ny))
            area_pct = (count * 100.0) / total_px
            if 0.025 <= area_pct <= 0.65:
                blobs.append((sum_x / (count * work_size), sum_y / (count * work_size), area_pct))

    blobs.sort(key=lambda b: b[2], reverse=True)
    return blobs[:12]


def _match_sensus820_triangle(
    blobs: List[Tuple[float, float, float]],
) -> Optional[Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]]:
    """
    Matches the rigid clockwise 3-dial triangle `(x0,1, x0,01, x0,001)` on an upright Sensus 820.
    Tolerates ±18% framing shift and ±20 deg rotation while rejecting non-meter / modulator blobs.
    """
    best_triple = None
    best_score = 1e9

    for i, b1 in enumerate(blobs):
        if not (0.50 <= b1[0] <= 0.96 and 0.26 <= b1[1] <= 0.74):
            continue
        for j, b2 in enumerate(blobs):
            if j == i or not (0.44 <= b2[0] <= 0.94 and 0.48 <= b2[1] <= 0.95):
                continue
            dx12 = b2[0] - b1[0]
            dy12 = b2[1] - b1[1]
            d12 = math.hypot(dx12, dy12)
            if not (0.12 <= d12 <= 0.36):
                continue
            a12 = math.degrees(math.atan2(dy12, dx12))
            d_a12 = _signed_angle_diff_deg(a12, NOMINAL_ANGLE_12_DEG)
            if abs(d_a12) > 20.0:
                continue

            for k, b3 in enumerate(blobs):
                if k in (i, j) or not (0.24 <= b3[0] <= 0.74 and 0.56 <= b3[1] <= 0.97):
                    continue
                dx23 = b3[0] - b2[0]
                dy23 = b3[1] - b2[1]
                d23 = math.hypot(dx23, dy23)
                if not (0.12 <= d23 <= 0.36):
                    continue
                ratio = d23 / d12
                if not (0.78 <= ratio <= 1.28):
                    continue
                a23 = math.degrees(math.atan2(dy23, dx23))
                d_a23 = _signed_angle_diff_deg(a23, NOMINAL_ANGLE_23_DEG)
                if abs(d_a23) > 20.0:
                    continue
                leg_diff = _signed_angle_diff_deg(a23, a12)
                diff_ang = abs(_signed_angle_diff_deg(leg_diff, NOMINAL_DIFF_DEG))
                if diff_ang > 16.0:
                    continue

                score = (
                    abs(ratio - 1.02) * 30.0
                    + diff_ang
                    + abs(d_a12) * 0.5
                    + abs(d_a23) * 0.5
                )
                if score < best_score:
                    best_score = score
                    best_triple = (b1, b2, b3)

    return best_triple


def _measure_single_pointer(
    img: Image.Image,
    nx: float,
    ny: float,
    roi_frac: float = 0.075,
) -> Optional[DialMeasurement]:
    """
    Measures one red pointer's pivot center, sharp tip angle, elongation, and angular
    coherence at full image resolution using adaptive red thresholding, interior hole-fill,
    and 8-connected Chamfer distance transform.
    """
    w, h = img.size
    cx0 = int(round(nx * w))
    cy0 = int(round(ny * h))
    rad = max(20, int(round(roi_frac * min(w, h))))
    x0 = max(0, cx0 - rad)
    y0 = max(0, cy0 - rad)
    x1 = min(w, cx0 + rad)
    y1 = min(h, cy0 + rad)
    rw, rh = x1 - x0, y1 - y0
    if rw < 16 or rh < 16:
        return None

    crop = img.crop((x0, y0, x1, y1))
    px = crop.load()

    scores: List[int] = []
    grid = [[0] * rw for _ in range(rh)]
    for y in range(rh):
        for x in range(rw):
            r, g, b = px[x, y]
            s = r - (g if g >= b else b)
            grid[y][x] = s
            if s > 20 and r > 55:
                scores.append(s)

    if len(scores) < 35:
        return None

    scores.sort()
    p95 = scores[int(len(scores) * 0.95)]
    thresh = max(24, int(round(p95 * 0.34)))

    raw_mask = Image.new("L", (rw, rh), 0)
    rm_px = raw_mask.load()
    for y in range(rh):
        for x in range(rw):
            if grid[y][x] >= thresh and px[x, y][0] > 55:
                rm_px[x, y] = 255

    ksize = 5 if min(w, h) >= 700 else 3
    closed = raw_mask.filter(ImageFilter.MaxFilter(ksize)).filter(ImageFilter.MinFilter(ksize))
    cpx = closed.load()

    # Keep the single connected component closest to ROI center
    visited = [[False] * rw for _ in range(rh)]
    best_comp: Optional[List[Tuple[int, int]]] = None
    best_dist = 1e9
    rcx, rcy = rw / 2.0, rh / 2.0

    for y in range(rh):
        for x in range(rw):
            if cpx[x, y] < 128 or visited[y][x]:
                continue
            q = deque([(x, y)])
            visited[y][x] = True
            comp: List[Tuple[int, int]] = []
            while q:
                ax, ay = q.popleft()
                comp.append((ax, ay))
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    ax2, ay2 = ax + dx, ay + dy
                    if 0 <= ax2 < rw and 0 <= ay2 < rh and cpx[ax2, ay2] >= 128 and not visited[ay2][ax2]:
                        visited[ay2][ax2] = True
                        q.append((ax2, ay2))
            if len(comp) < 30:
                continue
            mx = sum(p[0] for p in comp) / len(comp)
            my = sum(p[1] for p in comp) / len(comp)
            d = math.hypot(mx - rcx, my - rcy)
            if d < best_dist:
                best_dist = d
                best_comp = comp

    if not best_comp:
        return None

    # Fill interior holes (such as the dark-grey center cap inside x0,1)
    comp_mask = [[0] * rw for _ in range(rh)]
    for ax, ay in best_comp:
        comp_mask[ay][ax] = 1
    bg = [[False] * rw for _ in range(rh)]
    q = deque()
    for x in range(rw):
        for y in (0, rh - 1):
            if not comp_mask[y][x] and not bg[y][x]:
                bg[y][x] = True
                q.append((x, y))
    for y in range(rh):
        for x in (0, rw - 1):
            if not comp_mask[y][x] and not bg[y][x]:
                bg[y][x] = True
                q.append((x, y))
    while q:
        ax, ay = q.popleft()
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            ax2, ay2 = ax + dx, ay + dy
            if 0 <= ax2 < rw and 0 <= ay2 < rh and not comp_mask[ay2][ax2] and not bg[ay2][ax2]:
                bg[ay2][ax2] = True
                q.append((ax2, ay2))

    filled = [[0 if bg[y][x] else 1 for x in range(rw)] for y in range(rh)]
    filled_pts = [(x, y) for y in range(rh) for x in range(rw) if filled[y][x]]
    if len(filled_pts) < 30:
        return None

    # 8-connected Chamfer distance transform (10 orthogonal, 14 diagonal)
    inf = 10**9
    dist = [[0 if not filled[y][x] else inf for x in range(rw)] for y in range(rh)]
    for y in range(rh):
        for x in range(rw):
            if dist[y][x] == 0:
                continue
            b = dist[y][x]
            if x > 0:
                b = min(b, dist[y][x - 1] + 10)
            if y > 0:
                b = min(b, dist[y - 1][x] + 10)
            if x > 0 and y > 0:
                b = min(b, dist[y - 1][x - 1] + 14)
            if x + 1 < rw and y > 0:
                b = min(b, dist[y - 1][x + 1] + 14)
            dist[y][x] = b
    for y in range(rh - 1, -1, -1):
        for x in range(rw - 1, -1, -1):
            if dist[y][x] == 0:
                continue
            b = dist[y][x]
            if x + 1 < rw:
                b = min(b, dist[y][x + 1] + 10)
            if y + 1 < rh:
                b = min(b, dist[y + 1][x] + 10)
            if x + 1 < rw and y + 1 < rh:
                b = min(b, dist[y + 1][x + 1] + 14)
            if x > 0 and y + 1 < rh:
                b = min(b, dist[y + 1][x - 1] + 14)
            dist[y][x] = b

    max_d = max(dist[y][x] for x, y in filled_pts)
    hub_r = max(1.0, max_d / 10.0)
    core = [(x, y) for x, y in filled_pts if dist[y][x] >= max(10, max_d - 10)]
    hx = sum(p[0] for p in core) / len(core)
    hy = sum(p[1] for p in core) / len(core)

    def _tip_stats(px_c: float, py_c: float, ref_r: float) -> Tuple[float, float, float, float]:
        sorted_pts = sorted(
            filled_pts, key=lambda p: math.hypot(p[0] - px_c, p[1] - py_c), reverse=True
        )
        top_k = sorted_pts[: max(6, len(sorted_pts) // 40)]
        tx = sum(p[0] for p in top_k) / len(top_k)
        ty = sum(p[1] for p in top_k) / len(top_k)
        tip_r = math.hypot(tx - px_c, ty - py_c)
        ux = sum(
            (p[0] - px_c) / max(1e-6, math.hypot(p[0] - px_c, p[1] - py_c))
            for p in top_k
        ) / len(top_k)
        uy = sum(
            (p[1] - py_c) / max(1e-6, math.hypot(p[0] - px_c, p[1] - py_c))
            for p in top_k
        ) / len(top_k)
        deg = math.degrees(math.atan2(tx - px_c, -(ty - py_c))) % 360.0
        return deg, tip_r / max(1.0, ref_r), math.hypot(ux, uy), tip_r

    deg, elong, coherence, _ = _tip_stats(hx, hy, hub_r)

    # If a hollow ring leaked open (e.g. broken dark-grey cap on x0,1 yielding elong > 2.5),
    # recenter on the component centroid + median radius so the pivot stays centered in the ring.
    if elong > 2.5:
        hx = sum(p[0] for p in filled_pts) / len(filled_pts)
        hy = sum(p[1] for p in filled_pts) / len(filled_pts)
        dists = sorted(math.hypot(p[0] - hx, p[1] - hy) for p in filled_pts)
        med_r = max(1.0, dists[len(dists) // 2])
        deg, elong, coherence, _ = _tip_stats(hx, hy, med_r)

    valid = elong >= MIN_TIP_ELONGATION and coherence >= MIN_TIP_COHERENCE
    return DialMeasurement(
        pos=(deg / 36.0) % 10.0,
        angle_deg=deg,
        elongation=elong,
        coherence=coherence,
        valid=valid,
        pivot_norm=((x0 + hx) / float(w), (y0 + hy) / float(h)),
    )


def detect_sensus820_pointers(image_bytes: bytes) -> Optional[CVPointerResult]:
    """
    Runs full deterministic red-pointer detection and 10:1 Vernier gear lock verification
    on a pre-processed upright Sensus 820 JPEG. Returns `None` cleanly whenever the 3-dial
    Sensus 820 triangle cannot be reliably located.
    """
    try:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception:
        return None

    if min(img.size) < 128:
        return None

    blobs = _find_coarse_red_blobs(img)
    if len(blobs) < 3:
        return None

    triple = _match_sensus820_triangle(blobs)
    if triple is None:
        return None

    m1 = _measure_single_pointer(img, triple[0][0], triple[0][1])
    m2 = _measure_single_pointer(img, triple[1][0], triple[1][1])
    m3 = _measure_single_pointer(img, triple[2][0], triple[2][1])
    if m1 is None or m2 is None or m3 is None:
        return None

    # Compute residual meter tilt from the refined full-res pivot positions
    a12 = math.degrees(
        math.atan2(
            m2.pivot_norm[1] - m1.pivot_norm[1],
            m2.pivot_norm[0] - m1.pivot_norm[0],
        )
    )
    a23 = math.degrees(
        math.atan2(
            m3.pivot_norm[1] - m2.pivot_norm[1],
            m3.pivot_norm[0] - m2.pivot_norm[0],
        )
    )
    tilt_deg = max(
        -15.0,
        min(
            15.0,
            (
                _signed_angle_diff_deg(a12, NOMINAL_ANGLE_12_DEG)
                + _signed_angle_diff_deg(a23, NOMINAL_ANGLE_23_DEG)
            )
            / 2.0,
        ),
    )

    def _apply_tilt(m: DialMeasurement) -> DialMeasurement:
        adj_deg = (m.angle_deg - tilt_deg) % 360.0
        return DialMeasurement(
            pos=(adj_deg / 36.0) % 10.0,
            angle_deg=adj_deg,
            elongation=m.elongation,
            coherence=m.coherence,
            valid=m.valid,
            pivot_norm=m.pivot_norm,
        )

    d01 = _apply_tilt(m1)
    d001 = _apply_tilt(m2)
    d0001 = _apply_tilt(m3)

    if not (d01.valid and d001.valid):
        return None

    if d0001.valid:
        p0001: Optional[int] = int(math.floor(d0001.pos)) % 10
        best_k001 = 0
        err_001 = 10.0
        for k in range(10):
            cand = (k + d0001.pos / 10.0) % 10.0
            e = _circ_dist_10(d001.pos, cand)
            if e < err_001:
                err_001 = e
                best_k001 = k
        phase_001 = (best_k001 + d0001.pos / 10.0) % 10.0
        best_k01 = 0
        err_01 = 10.0
        for k in range(10):
            cand = (k + phase_001 / 10.0) % 10.0
            e = _circ_dist_10(d01.pos, cand)
            if e < err_01:
                err_01 = e
                best_k01 = k

        gear_locked = err_001 <= MAX_CV_VERNIER_ERR and err_01 <= MAX_CV_VERNIER_ERR
        two_dial_locked = err_01 <= MAX_CV_VERNIER_ERR
        return CVPointerResult(
            dial_01=d01,
            dial_001=d001,
            dial_0001=d0001,
            pointer_01=best_k01,
            pointer_001=best_k001,
            pointer_0001=p0001,
            err_01=err_01,
            err_001=err_001,
            tilt_deg=tilt_deg,
            gear_locked=gear_locked,
            two_dial_locked=two_dial_locked,
        )

    # Fallback when x0,001 tip is occluded (e.g. behind the 2-3 clear glass peg): 2-dial lock
    best_k001 = int(math.floor(d001.pos)) % 10
    best_k01 = 0
    err_01 = 10.0
    for k in range(10):
        cand = (k + d001.pos / 10.0) % 10.0
        e = _circ_dist_10(d01.pos, cand)
        if e < err_01:
            err_01 = e
            best_k01 = k
    return CVPointerResult(
        dial_01=d01,
        dial_001=d001,
        dial_0001=d0001,
        pointer_01=best_k01,
        pointer_001=best_k001,
        pointer_0001=None,
        err_01=err_01,
        err_001=None,
        tilt_deg=tilt_deg,
        gear_locked=False,
        two_dial_locked=err_01 <= MAX_CV_VERNIER_ERR,
    )
