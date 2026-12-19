import io
from typing import Any, Dict, Optional, Tuple
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

MAX_DECODED_IMAGE_PIXELS = 25_000_000


def _build_disk_mask(size: Tuple[int, int], radius_ratio: float) -> Image.Image:
    """Returns an 'L' mask with 255 inside a centered circle of radius `radius_ratio * min(W, H)`."""
    w, h = size
    mask = Image.new("L", (w, h), 0)
    r = max(1.0, min(w, h) * radius_ratio)
    cx, cy = w / 2.0, h / 2.0
    draw = ImageDraw.Draw(mask)
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    return mask


def _apply_neutral_white_balance(
    img: Image.Image,
    valid_mask: Optional[Image.Image] = None,
) -> Image.Image:
    """
    Neutralizes strong color casts (such as magenta/purple shifts caused by narrow-band
    WS2812B RGB LEDs interacting with IMX477 AWB inside a closed shroud) using bright,
    non-specular, non-red pixels strictly inside the inner circular Sensus 820 dial face.

    Sampling the inner dial disk avoids letting the bright outer plastic housing or
    rotated corner padding skew white-balance gains and tint the recessed dial face purple.
    """
    sample_size = (160, 160)
    small = img.resize(sample_size, Image.Resampling.BILINEAR)
    mask_small = (
        valid_mask.resize(sample_size, Image.Resampling.NEAREST)
        if valid_mask is not None
        else None
    )
    r_ch, g_ch, b_ch = small.split()
    r_bytes = r_ch.tobytes()
    g_bytes = g_ch.tobytes()
    b_bytes = b_ch.tobytes()
    m_bytes = mask_small.tobytes() if mask_small is not None else None

    w, h = sample_size
    cx, cy = w / 2.0, h / 2.0
    max_r2 = (min(w, h) * 0.36) ** 2

    def _collect(inner_only: bool) -> Tuple[list, list, list]:
        r_vals, g_vals, b_vals = [], [], []
        for idx_px, (r, g, b) in enumerate(zip(r_bytes, g_bytes, b_bytes)):
            if m_bytes is not None and m_bytes[idx_px] < 128:
                continue
            if inner_only:
                py, px = divmod(idx_px, w)
                dx = px - cx
                dy = py - cy
                if (dx * dx + dy * dy) > max_r2:
                    continue
            mx = r if r >= g and r >= b else (g if g >= b else b)
            mn = r if r <= g and r <= b else (g if g <= b else b)
            # Exclude dark roller/shroud pixels, clipped LED specular dots, and bright red pointers
            if 30 < mx < 248 and mn > 15 and not (r > g + 60 and r > b + 60):
                r_vals.append(r)
                g_vals.append(g)
                b_vals.append(b)
        return r_vals, g_vals, b_vals

    r_vals, g_vals, b_vals = _collect(inner_only=True)
    if len(r_vals) < 80:
        r_vals, g_vals, b_vals = _collect(inner_only=False)
    if len(r_vals) < 80:
        return img

    r_vals.sort()
    g_vals.sort()
    b_vals.sort()
    idx = int(len(r_vals) * 0.78)
    r_ref = max(1.0, float(r_vals[idx]))
    g_ref = max(1.0, float(g_vals[idx]))
    b_ref = max(1.0, float(b_vals[idx]))

    gray_ref = (r_ref + g_ref + b_ref) / 3.0
    gains: Tuple[float, float, float] = (
        max(0.55, min(2.4, gray_ref / r_ref)),
        max(0.55, min(2.4, gray_ref / g_ref)),
        max(0.55, min(2.4, gray_ref / b_ref)),
    )

    # Skip LUT merge when image is already nearly neutral (within ±3% per channel)
    if all(0.97 <= g <= 1.03 for g in gains):
        return img

    bands = img.split()
    balanced = []
    for band, gain in zip(bands, gains):
        lut = [min(255, int(round(i * gain))) for i in range(256)]
        balanced.append(band.point(lut))
    return Image.merge("RGB", tuple(balanced))


def _rotate_and_crop_circular_dial(
    img: Image.Image,
    rotate_deg: int,
    margin: float,
) -> Tuple[Image.Image, Image.Image]:
    """
    Rotates the full raw sensor photo clockwise by `rotate_deg` (0–359°) BEFORE cropping,
    then extracts a unified 1:1 square centered on the circular Sensus 820 dial face.

    Rotating the full 4:3 capture first avoids clipping the top/bottom bezel (and crowding
    `x0,001`) along the short sensor axis while eliminating wide outer housing & corner waste.
    Returns `(cropped_img, valid_pixel_mask)` where `valid_pixel_mask` is 255 on real camera
    pixels and 0 on any rotated corner padding.
    """
    orig_w, orig_h = img.size
    deg = int(rotate_deg) % 360
    valid_mask = Image.new("L", (orig_w, orig_h), 255)

    if deg != 0:
        img = img.rotate(
            -deg,
            expand=True,
            resample=Image.Resampling.BICUBIC,
            fillcolor=(18, 18, 18),
        )
        valid_mask = valid_mask.rotate(
            -deg,
            expand=True,
            resample=Image.Resampling.NEAREST,
            fillcolor=0,
        )

    rot_w, rot_h = img.size
    min_orig = min(orig_w, orig_h)
    # Scale the square side gently with margin (1.25x instead of 2.0x) so typical
    # margin values (0.04–0.08) keep full circular bezel headroom around x0,001.
    target_side = max(64, int(round(min_orig * (1.0 - 1.25 * margin))))
    side = min(rot_w, rot_h, target_side)

    left = max(0, (rot_w - side) // 2)
    top = max(0, (rot_h - side) // 2)
    box = (left, top, left + side, top + side)
    return img.crop(box), valid_mask.crop(box)


def _apply_valid_disk_autocontrast(
    img: Image.Image,
    valid_mask: Image.Image,
    low_cutoff_pct: float = 0.5,
    high_cutoff_pct: float = 0.2,
) -> Image.Image:
    """
    Applies a tone-preserving contrast stretch whose black/white percentiles are measured
    strictly from valid interior circular-dial pixels, so rotated corner padding never
    skews the dark-point histogram.
    """
    disk_mask = _build_disk_mask(img.size, radius_ratio=0.45)
    sample_mask = ImageChops.darker(valid_mask, disk_mask)
    hist = img.convert("L").histogram(mask=sample_mask)
    total = sum(hist)
    if total < 64:
        return img

    low_target = total * (low_cutoff_pct / 100.0)
    high_target = total * (high_cutoff_pct / 100.0)

    lo = 0
    acc = 0
    for i, count in enumerate(hist):
        acc += count
        if acc > low_target:
            lo = i
            break

    hi = 255
    acc = 0
    for i in range(255, -1, -1):
        acc += hist[i]
        if acc > high_target:
            hi = i
            break

    if hi - lo < 12:
        return img

    scale = 255.0 / float(hi - lo)
    lut = [0 if i <= lo else (255 if i >= hi else int(round((i - lo) * scale))) for i in range(256)]
    r_ch, g_ch, b_ch = img.split()
    return Image.merge("RGB", (r_ch.point(lut), g_ch.point(lut), b_ch.point(lut)))


def _enhance_dial_chroma(img: Image.Image) -> Image.Image:
    """
    Dampens residual green/purple LED color casts on the white dial and black roller
    while selectively boosting red dominance on the three analog pointers.
    """
    r_ch, g_ch, b_ch = img.split()
    max_gb = ImageChops.lighter(g_ch, b_ch)
    red_excess = ImageChops.subtract(r_ch, max_gb)
    red_mask = red_excess.point(lambda x: 0 if x <= 20 else min(255, (x - 20) * 6))

    gray = img.convert("L")
    desat = Image.merge("RGB", (gray, gray, gray))
    clean_bg = Image.blend(img, desat, 0.35)
    vivid_red = ImageEnhance.Color(img).enhance(1.30)
    return Image.composite(vivid_red, clean_bg, red_mask)


def preprocess_meter_image(
    image_bytes: bytes, calibration: Dict[str, Any]
) -> bytes:
    """
    Pre-processes the raw Sensus 820 photo into a single unified upright 1:1 circular-dial
    image for the Vision LLM (preserving exact inter-dial spatial topology):
      1. Rotates the full raw capture clockwise by `rotate_deg` (0–359°) BEFORE cropping
         so oblique angles never clip the top/bottom bezel, then crops a centered square
         circular-dial frame controlled by `center_crop_margin` (0.0–0.35).
      2. Neutralizes narrow-band LED/AWB color casts using strictly inner-dial pixels.
      3. Resizes proportionally to `target_max_dim` (default 1024×1024 px).
      4. Applies valid-disk tone-preserving autocontrast (ignoring rotated corner fill),
         selective red-pointer chroma isolation (dampening purple/green background casts),
         and clean unsharp-mask edge crispening.
    """
    try:
        with Image.open(io.BytesIO(image_bytes)) as opened:
            w_raw, h_raw = opened.size
            if w_raw <= 0 or h_raw <= 0 or (w_raw * h_raw) > MAX_DECODED_IMAGE_PIXELS:
                raise ValueError(
                    f"Image dimensions ({w_raw}x{h_raw}) exceed max allowed pixel count ({MAX_DECODED_IMAGE_PIXELS})"
                )
            transposed = ImageOps.exif_transpose(opened)
            img = transposed.convert("RGB")
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Invalid image data: {exc}") from exc

    margin = max(0.0, min(0.35, float(calibration.get("center_crop_margin", 0.04))))
    rotate_deg = int(calibration.get("rotate_deg", 270)) % 360

    img, valid_mask = _rotate_and_crop_circular_dial(img, rotate_deg, margin)
    img = _apply_neutral_white_balance(img, valid_mask=valid_mask)

    max_dim = max(256, int(calibration.get("target_max_dim", 1024)))
    w, h = img.size
    if max(w, h) > max_dim:
        scale = max_dim / float(max(w, h))
        new_size = (max(1, int(round(w * scale))), max(1, int(round(h * scale))))
        img = img.resize(new_size, Image.Resampling.LANCZOS)
        valid_mask = valid_mask.resize(new_size, Image.Resampling.NEAREST)

    img = _apply_valid_disk_autocontrast(img, valid_mask, low_cutoff_pct=0.5, high_cutoff_pct=0.2)
    img = _enhance_dial_chroma(img)
    img = img.filter(ImageFilter.UnsharpMask(radius=1.4, percent=135, threshold=2))

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)
    return buf.getvalue()
