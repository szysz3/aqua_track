import asyncio
import base64
import json
import logging
import math
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from .config import Settings, normalize_llm_base_url
from .database import ROLLER_TURNING_FRAC, decompose_reading_m3, redact_sensitive_text
from .pointer_cv import CVPointerResult

logger = logging.getLogger(__name__)
TRANSIENT_HTTP_STATUS_CODES = {408, 429, 500, 502, 503, 504}
VERNIER_SNAP_MAX_ERR = 0.32
VERNIER_CONFLICT_MIN_ERR = 0.38
# A single wrong m³ roller digit moves the total by >= 1 m³, and the pointer CV cannot see the
# roller, so any larger jump needs a second look before it may advance total_increasing.
LARGE_JUMP_VERIFY_M3 = 0.5
JUMP_PASS_AGREEMENT_M3 = 0.05


@dataclass
class OCRReadingResult:
    digital_m3: int
    pointer_01: int
    pointer_001: int
    reading_m3: float
    confidence: str
    raw_response: str
    pointer_0001: int = 0
    visual_notes: Optional[str] = None
    dial_01_pos: Optional[float] = None
    dial_001_pos: Optional[float] = None
    dial_0001_pos: Optional[float] = None
    gear_conflict: Optional[str] = None


@dataclass
class PlausibilityResult:
    accepted: bool
    reason: Optional[str] = None


def _circ_dist_10(a: float, b: float) -> float:
    """Shortest angular distance in dial ticks [0.0, 5.0] on a 0–10 circular sub-dial."""
    diff = abs((a - b) % 10.0)
    return min(diff, 10.0 - diff)


def _parse_optional_dial_pos(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    try:
        pos = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(pos) or not (-0.5 <= pos <= 10.5):
        return None
    return round(pos % 10.0, 2)


def reconcile_subdial_phases(
    pointer_01: int,
    pointer_001: int,
    pointer_0001: Optional[int],
    dial_01_pos: Optional[float] = None,
    dial_001_pos: Optional[float] = None,
    dial_0001_pos: Optional[float] = None,
) -> Tuple[int, int, int, Optional[str]]:
    """
    Deterministic 10:1 mechanical Vernier phase unwrapping across the Sensus 820 analog
    sub-dials (`x0,001` -> `x0,01` -> `x0,1`).

    Because the three pointers are mechanically coupled 10:1, an upper dial's true
    continuous position is `C(k) = (k + lower_phase / 10.0) % 10.0`.
    - When `err <= 0.32` ticks (~11.5°), snaps boundary rounding errors (e.g. visual 3.95
      with lower dial 9 erroneously rounded to 4 -> snaps cleanly back to 3).
    - When `err >= 0.38` ticks (~13.7°), flags a mechanical gear conflict (e.g. reading
      the rounded teardrop hub 180° opposite the pointed tip yields err ≈ 0.50 ticks).
    """
    p01 = max(0, min(9, int(pointer_01)))
    p001 = max(0, min(9, int(pointer_001)))
    has_p0001 = pointer_0001 is not None
    p0001 = max(0, min(9, int(pointer_0001))) if has_p0001 else 0
    conflicts: List[str] = []

    phase_0001: Optional[float] = None
    if has_p0001:
        if dial_0001_pos is not None:
            v0001 = float(dial_0001_pos) % 10.0
            phase_0001 = (
                v0001
                if _circ_dist_10(v0001, (p0001 + 0.5) % 10.0) <= 1.2
                else float(p0001) + 0.5
            )
        else:
            phase_0001 = float(p0001) + 0.5

    # Unwrap x0,01 against x0,001
    if dial_001_pos is not None and phase_0001 is not None:
        v001 = float(dial_001_pos) % 10.0
        best_k001 = p001
        best_err001 = 10.0
        for k in range(10):
            cand = (k + phase_0001 / 10.0) % 10.0
            err = _circ_dist_10(v001, cand)
            if err < best_err001:
                best_err001 = err
                best_k001 = k
        if best_err001 <= VERNIER_SNAP_MAX_ERR:
            if best_k001 != p001:
                logger.info(
                    "Vernier phase snapped pointer_001: %d -> %d (dial_001_pos=%.2f, x0.001_phase=%.2f, err=%.2f)",
                    p001,
                    best_k001,
                    v001,
                    phase_0001,
                    best_err001,
                )
                p001 = best_k001
        elif best_err001 >= VERNIER_CONFLICT_MIN_ERR:
            conflicts.append(
                f"x0,01 visual pos {v001:.2f} conflicts with x0,001={p0001} "
                f"(phase mismatch {best_err001:.2f} ticks; expected fractional .{p0001})"
            )

    # Unwrap x0,1 against x0,01 (using unwrapped p001 + phase_0001)
    if phase_0001 is not None:
        phase_001 = (p001 + phase_0001 / 10.0) % 10.0
    elif dial_001_pos is not None:
        v001 = float(dial_001_pos) % 10.0
        phase_001 = (
            v001
            if _circ_dist_10(v001, (p001 + 0.5) % 10.0) <= 1.2
            else float(p001) + 0.5
        )
    else:
        phase_001 = float(p001) + 0.5

    if dial_01_pos is not None:
        v01 = float(dial_01_pos) % 10.0
        best_k01 = p01
        best_err01 = 10.0
        for k in range(10):
            cand = (k + phase_001 / 10.0) % 10.0
            err = _circ_dist_10(v01, cand)
            if err < best_err01:
                best_err01 = err
                best_k01 = k
        if best_err01 <= VERNIER_SNAP_MAX_ERR:
            if best_k01 != p01:
                logger.info(
                    "Vernier phase snapped pointer_01: %d -> %d (dial_01_pos=%.2f, x0.01_phase=%.2f, err=%.2f)",
                    p01,
                    best_k01,
                    v01,
                    phase_001,
                    best_err01,
                )
                p01 = best_k01
        elif best_err01 >= VERNIER_CONFLICT_MIN_ERR:
            conflicts.append(
                f"x0,1 visual pos {v01:.2f} conflicts with x0,01={p001} "
                f"(phase mismatch {best_err01:.2f} ticks; expected fractional .{p001})"
            )

    gear_conflict = "; ".join(conflicts) if conflicts else None
    return p01, p001, p0001, gear_conflict


def reconcile_meter_reading(
    digital_m3: int,
    pointer_01: int,
    pointer_001: int,
    previous_reading_m3: Optional[float] = None,
    pointer_0001: int = 0,
) -> float:
    """
    Combines integer m³ roller and decimal pointers (x0.1, x0.01, x0.001) and resolves
    mechanical water-meter rollover transitions against the previous reading.
    """
    p01 = max(0, min(9, int(pointer_01)))
    p001 = max(0, min(9, int(pointer_001)))
    p0001 = max(0, min(9, int(pointer_0001)))
    dig = max(0, int(digital_m3))

    candidate = round(dig + p01 * 0.1 + p001 * 0.01 + p0001 * 0.001, 3)

    if previous_reading_m3 is None:
        return candidate

    prev = round(float(previous_reading_m3), 3)

    # Case 1: Early integer roller increment right before pointer_01 crosses 9 -> 0.
    # Tightly scoped to p01 >= 8 and small adjusted delta (<= 0.15 m³) so genuine
    # high-volume usage (e.g. +1.20 m³ garden watering landing on .80) is never decremented.
    if p01 >= 8 and 0.85 <= (candidate - prev) <= 1.15:
        adjusted = round((dig - 1) + p01 * 0.1 + p001 * 0.01 + p0001 * 0.001, 3)
        if adjusted >= prev - 0.02 and (adjusted - prev) <= 0.15:
            logger.info(
                "Reconciled early mechanical roller rollover: %.3f -> %.3f (prev=%.3f)",
                candidate,
                adjusted,
                prev,
            )
            return max(prev, adjusted)

    # Case 2: Late integer roller increment right after pointer_01 crossed 9 -> 0.
    # Tightly scoped to previous readings near a rollover boundary (>= .80) and a small
    # positive rollover delta (<= 0.25 m³) so glare causing a misread pointer_01=0 when
    # prev=.75 is caught as a backward jump instead of silently adding +1.00 m³!
    prev_frac = round(prev - int(prev), 3)
    if p01 <= 2 and prev_frac >= 0.80 and (prev - candidate) >= 0.70:
        adjusted = round((dig + 1) + p01 * 0.1 + p001 * 0.01 + p0001 * 0.001, 3)
        if adjusted >= prev and round(adjusted - prev, 3) <= 0.25:
            logger.info(
                "Reconciled lagging mechanical roller rollover: %.3f -> %.3f (prev=%.3f)",
                candidate,
                adjusted,
                prev,
            )
            return adjusted

    # Case 3: Minor pointer jitter (<= 25 L backwards) — enforce physical monotonicity.
    # Anything larger (> 25 L) flows through CV fusion, Pass-2 verification, and quarantine
    # instead of being silently clamped to the previous reading.
    if prev > candidate and (prev - candidate) <= 0.025:
        logger.info(
            "Clamped minor pointer jitter to maintain monotonicity: %.3f -> %.3f",
            candidate,
            prev,
        )
        return prev

    return candidate


def validate_reading_plausibility(
    reading_m3: float,
    confidence: str,
    previous_reading_m3: Optional[float],
    elapsed_hours: Optional[float] = None,
    max_flow_m3h: float = 3.0,
) -> PlausibilityResult:
    """
    Guards Home Assistant's `total_increasing` Water Dashboard and future LLM prompts
    against poisoned outlier readings (e.g. glare/droplet making 01330 look like 01830).
    """
    if confidence in ("unreadable", "failed"):
        return PlausibilityResult(False, f"unreadable_confidence ({confidence})")

    if previous_reading_m3 is None:
        if confidence == "low":
            return PlausibilityResult(False, "low_confidence_without_baseline")
        return PlausibilityResult(True, None)

    delta = round(reading_m3 - previous_reading_m3, 3)

    # 1. Impossible backward jump (> 25 L backwards that wasn't a rollover)
    if delta < -0.001:
        return PlausibilityResult(
            False,
            f"backward_jump ({reading_m3:.3f} < previous {previous_reading_m3:.3f} m³)",
        )

    # 2. Impossible forward spike exceeding residential DN20 physical plumbing capacity
    hours = max(1.0, float(elapsed_hours)) if elapsed_hours is not None else 4.0
    max_allowed_jump = max(3.0, hours * max(0.5, float(max_flow_m3h)))
    if delta > max_allowed_jump:
        return PlausibilityResult(
            False,
            f"implausible_spike (+{delta:.3f} m³ in {hours:.1f}h exceeds +{max_allowed_jump:.2f} m³ limit)",
        )

    # 3. Low confidence accompanied by any significant jump (> 0.05 m³ / 50 L):
    #    forces Pass-2 verification or quarantine so blurry/glare guesses cannot poison total_increasing.
    if confidence == "low" and delta > 0.05:
        return PlausibilityResult(
            False, f"low_confidence_jump (+{delta:.3f} m³)"
        )

    return PlausibilityResult(True, None)


def is_large_jump(reading_m3: float, previous_reading_m3: Optional[float]) -> bool:
    return (
        previous_reading_m3 is not None
        and round(reading_m3 - previous_reading_m3, 3) > LARGE_JUMP_VERIFY_M3
    )


def confirm_large_jump(
    reading_m3: float,
    previous_reading_m3: float,
    pass1_reading_m3: Optional[float],
) -> PlausibilityResult:
    """
    Decides whether a physically possible but large jump is trustworthy. `pass1_reading_m3` is
    the first pass's value when a second pass produced `reading_m3`, or None without a second pass.
    """
    delta = round(reading_m3 - previous_reading_m3, 3)

    # The m³ roller already turns while x0,1 is at 8-9, so N.9 is easily read as (N+1).9 by every
    # pass. If one m³ less also fits, wait for the next photo, when the roller has settled.
    frac = round(reading_m3 - int(reading_m3), 3)
    if frac >= ROLLER_TURNING_FRAC and delta >= 0.98:
        return PlausibilityResult(
            False, f"ambiguous_rollover (+{delta:.3f} m³ while the m³ roller is turning)"
        )
    if pass1_reading_m3 is None:
        return PlausibilityResult(
            False, f"unverified_jump (+{delta:.3f} m³ without a second pass)"
        )
    if abs(reading_m3 - pass1_reading_m3) > JUMP_PASS_AGREEMENT_M3:
        return PlausibilityResult(
            False,
            f"unconfirmed_jump (pass 1 read {pass1_reading_m3:.3f}, pass 2 read {reading_m3:.3f} m³)",
        )
    return PlausibilityResult(True, None)


def fuse_ocr_with_cv(
    ocr_result: OCRReadingResult,
    cv_result: Optional[CVPointerResult],
    previous_reading_m3: Optional[float] = None,
    elapsed_hours: Optional[float] = None,
    max_flow_m3h: float = 3.0,
    is_final_pass: bool = False,
) -> Tuple[OCRReadingResult, Optional[Dict[str, Any]], Optional[str]]:
    """
    Cross-verifies Vision LLM analog pointer readings against deterministic red-pointer
    CV geometry (`pointer_cv.detect_sensus820_pointers`) while keeping the LLM authoritative
    for `digital_m3` and glare/condensation legibility.

    Returns `(fused_result, cv_summary_dict, disagreement_hint_for_pass2)`.
    """
    if cv_result is None:
        return ocr_result, None, None

    if ocr_result.confidence in ("unreadable", "failed"):
        return ocr_result, cv_result.to_summary_dict("skipped_llm_unreadable"), None

    def _rebuild_with_pointers(p01: int, p001: int, p0001: int) -> OCRReadingResult:
        new_reading = reconcile_meter_reading(
            digital_m3=ocr_result.digital_m3,
            pointer_01=p01,
            pointer_001=p001,
            previous_reading_m3=previous_reading_m3,
            pointer_0001=p0001,
        )
        dig, f01, f001, f0001 = decompose_reading_m3(new_reading)
        return OCRReadingResult(
            digital_m3=dig,
            pointer_01=f01,
            pointer_001=f001,
            reading_m3=new_reading,
            confidence=ocr_result.confidence,
            raw_response=ocr_result.raw_response,
            pointer_0001=f0001,
            visual_notes=ocr_result.visual_notes,
            dial_01_pos=ocr_result.dial_01_pos,
            dial_001_pos=ocr_result.dial_001_pos,
            dial_0001_pos=ocr_result.dial_0001_pos,
            gear_conflict=None,
        )

    if cv_result.gear_locked and cv_result.pointer_0001 is not None:
        llm_triple = (ocr_result.pointer_01, ocr_result.pointer_001, ocr_result.pointer_0001)
        cv_triple = (cv_result.pointer_01, cv_result.pointer_001, cv_result.pointer_0001)

        # Case 1: Full 3-dial agreement between Vision LLM and deterministic CV geometry
        if llm_triple == cv_triple:
            status = "llm_cv_agreed_pass2" if is_final_pass else "llm_cv_agreed"
            return ocr_result, cv_result.to_summary_dict(status), None

        # Case 2: Major dials (x0,1 and x0,01) agree; only the tiny 1 L dial (x0,001) differs
        if (
            ocr_result.pointer_01 == cv_result.pointer_01
            and ocr_result.pointer_001 == cv_result.pointer_001
        ):
            if (
                cv_result.err_001 is not None
                and cv_result.err_001 <= 0.22
                and cv_result.err_01 <= 0.25
            ):
                refined = _rebuild_with_pointers(
                    cv_result.pointer_01, cv_result.pointer_001, cv_result.pointer_0001
                )
                logger.info(
                    "CV refined x0,001 pointer (10:1 locked, err_001=%.3f): %d -> %d (%.3f -> %.3f m³)",
                    cv_result.err_001,
                    ocr_result.pointer_0001,
                    cv_result.pointer_0001,
                    ocr_result.reading_m3,
                    refined.reading_m3,
                )
                return refined, cv_result.to_summary_dict("cv_refined_p0001"), None
            return ocr_result, cv_result.to_summary_dict("cv_p0001_diff_borderline"), None

        # Case 3: Major dial (x0,1 or x0,01) disagrees between LLM and 3-dial locked CV
        if not is_final_pass:
            hint = (
                f"Optical red-tip geometry measured x0,1≈{cv_result.dial_01.pos:.2f} (digit {cv_result.pointer_01}), "
                f"x0,01≈{cv_result.dial_001.pos:.2f} (digit {cv_result.pointer_001}), "
                f"x0,001≈{cv_result.dial_0001.pos:.2f} (digit {cv_result.pointer_0001}) "
                f"with 10:1 gear lock (err={cv_result.err_01:.2f}/{cv_result.err_001:.2f}), "
                f"disagreeing with initial pass ({ocr_result.pointer_01}/{ocr_result.pointer_001}/{ocr_result.pointer_0001})."
            )
            return ocr_result, cv_result.to_summary_dict("cv_llm_disagreed_pass1"), hint

        # Final pass still disagrees: adopt CV pointers only if tightly 10:1 locked & plausible
        if (
            cv_result.err_001 is not None
            and cv_result.err_001 <= 0.18
            and cv_result.err_01 <= 0.20
        ):
            candidate = _rebuild_with_pointers(
                cv_result.pointer_01, cv_result.pointer_001, cv_result.pointer_0001
            )
            cand_check = validate_reading_plausibility(
                reading_m3=candidate.reading_m3,
                confidence=candidate.confidence,
                previous_reading_m3=previous_reading_m3,
                elapsed_hours=elapsed_hours,
                max_flow_m3h=max_flow_m3h,
            )
            if cand_check.accepted:
                logger.warning(
                    "CV tightly-locked 3-dial geometry (err=%.3f/%.3f) overrode LLM pass 2 pointers: %.3f -> %.3f m³",
                    cv_result.err_01,
                    cv_result.err_001,
                    ocr_result.reading_m3,
                    candidate.reading_m3,
                )
                if candidate.confidence == "high":
                    candidate.confidence = "medium"
                return candidate, cv_result.to_summary_dict("cv_override_locked_pass2"), None

        return ocr_result, cv_result.to_summary_dict("cv_llm_disagreed_pass2"), None

    # Fallback: 2-dial CV lock (e.g. x0,001 hidden behind the 2-3 glass peg)
    if cv_result.two_dial_locked:
        if (
            ocr_result.pointer_01 == cv_result.pointer_01
            and ocr_result.pointer_001 == cv_result.pointer_001
        ):
            return ocr_result, cv_result.to_summary_dict("llm_cv_2dial_agreed"), None
        if not is_final_pass:
            hint = (
                f"Optical red-tip geometry measured x0,1≈{cv_result.dial_01.pos:.2f} (digit {cv_result.pointer_01}) "
                f"and x0,01≈{cv_result.dial_001.pos:.2f} (digit {cv_result.pointer_001}) "
                f"(x0,001 tip occluded), disagreeing with initial pass ({ocr_result.pointer_01}/{ocr_result.pointer_001})."
            )
            return ocr_result, cv_result.to_summary_dict("cv_2dial_disagreed_pass1"), hint
        return ocr_result, cv_result.to_summary_dict("cv_2dial_disagreed_pass2"), None

    return ocr_result, cv_result.to_summary_dict("cv_unlocked_ignored"), None


def build_single_call_prompt(
    previous_reading_m3: Optional[float],
    verification_hint: Optional[str] = None,
) -> str:
    prev_context = (
        f"Previous verified meter reading: {previous_reading_m3:.3f} m³. "
        f"Physical water meters never go backward, and typical residential usage between readings is 0.000 to 0.500 m³."
        if previous_reading_m3 is not None
        else "This is the initial reading (no prior baseline)."
    )

    extra_hint = f"\nCRITICAL RE-VERIFICATION WARNING:\n{verification_hint}\n" if verification_hint else ""

    return (
        "You are reading a Sensus 820 mechanical water meter from a single upright photo taken in an LED-lit dark garage.\n"
        "All four registers sit on one dial face and are mechanically coupled 10:1:\n"
        "- Top-center blue-bordered window (`m³`): 5-digit mechanical roller counter (`digital_m3`, white digits on black drums).\n"
        "- 3 o'clock sub-dial (`x0,1`, dark-grey center disc): 100 L/tick, numbered 0–9 clockwise with 0 at 12 o'clock and 5 at 6 o'clock.\n"
        "- 5 o'clock sub-dial (`x0,01`, tan center disc): 10 L/tick, numbered 0–9 clockwise with 0 at 12 o'clock and 5 at 6 o'clock.\n"
        "- 6:30 o'clock sub-dial (`x0,001`, tan center disc between `x0,01` and the magnifying dome): 1 L/tick, numbered 0–9 clockwise with 0 at 12 o'clock (a clear plastic glass peg sits over ticks 2–3).\n"
        "- Pointer anatomy: Each red pointer has a circular hub with ONE sharp triangular tip. ALWAYS read the SHARP POINTED TIP (never the rounded back of the hub).\n"
        "- Ignore the large red/silver bowtie modulator wheel inside the magnifying dome (7:30 o'clock) and the notched black leak-indicator disc in the center.\n\n"
        "Inspect and output values BOTTOM-UP (from finest dial `x0,001` up to `digital_m3`). Measure each dial's `dial_*_pos` INDEPENDENTLY from where its sharp red tip points on its own 0–9 outer tick ring (never distort one dial's visual position to fit another), then verify every 10:1 carry:\n"
        "1. `visual_notes`: One concise sentence noting the 5 roller digits, the 3 pointer tip clock directions, and whether any LED glare/blur actually touches an active digit stroke or pointer tip.\n"
        "2. `dial_0001_pos` & `pointer_0001` (`x0,001`, 1 L/tick): Report the independent visual tip position `0.0–9.9` (e.g. `4.8` when pointing straight down just before 5) and its integer floor `0–9`. Set both to `null` ONLY if the red tip is hidden behind the clear plastic glass peg at ticks 2–3.\n"
        "3. `dial_001_pos` & `pointer_001` (`x0,01`, 10 L/tick): Report the independent visual tip position `0.0–9.9` on `x0,01`'s own ticks, and its carried integer floor `0–9` (when visually right on a tick, cross-check `x0,001`: 7–9 means not crossed yet, 0–2 means crossed).\n"
        "4. `dial_01_pos` & `pointer_01` (`x0,1`, 100 L/tick): Report the independent visual tip position `0.0–9.9` on `x0,1`'s own ticks, and its carried integer floor `0–9` (when visually right on a tick, cross-check `x0,01`).\n"
        "5. `digital_m3`: The 5-digit integer roller value inside the `m³` box (ignore leading zeros, e.g. `01334` -> `1334`). Do not confuse small LED specular dots with digit strokes (3 vs 8, 0 vs 8). If the rightmost roller digit is mid-rollover, check `pointer_01`: if `pointer_01` is 7–9, the rollover has NOT finished yet.\n"
        "6. `confidence`: Calibrate strictly by legibility of the active digits and pointer tips:\n"
        "   - `\"high\"`: All 5 roller digits and the active red pointer tips on `x0,1` and `x0,01` (plus `x0,001` unless behind the fixed 2–3 peg) are clearly legible and mechanically consistent. LED reflection dots on blank dial areas, the chrome modulator dome, or away from active digit strokes/pointer tips MUST NOT downgrade `\"high\"` to `\"medium\"`.\n"
        "   - `\"medium\"`: Still readable, but glare/blur/condensation partially touches an active digit stroke or pointer tip, or `x0,001` is behind the 2–3 peg while `x0,01` sits directly on a tick.\n"
        "   - `\"low\"`: One or more active digits or `x0,1`/`x0,01` tips require guessing due to heavy blur, condensation, or direct glare over the stroke/tip.\n"
        "   - `\"unreadable\"`: Dark, severely defocused, or meter face not visible.\n\n"
        f"Context:\n{prev_context}{extra_hint}\n"
        "Respond ONLY with a valid JSON object matching this exact schema (no markdown fences, no extra text):\n"
        '{"visual_notes": "01334 crisp; red tips at x0,001~7.4, x0,01~3.7, x0,1~1.4; LED dots on blank left glass away from digits", "dial_0001_pos": 7.4, "pointer_0001": 7, "dial_001_pos": 3.7, "pointer_001": 3, "dial_01_pos": 1.4, "pointer_01": 1, "digital_m3": 1334, "confidence": "high"}'
    )


def _extract_json_object(raw_text: str) -> Dict[str, Any]:
    cleaned = raw_text.strip()
    # Fast path: valid JSON object directly or wrapped in markdown code fence
    fenced = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE).strip()
    for candidate in (cleaned, fenced):
        if candidate.startswith("{"):
            try:
                parsed = json.loads(candidate)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                pass

    # Fallback: scan for the first valid JSON object containing `digital_m3`
    decoder = json.JSONDecoder()
    first_dict: Optional[Dict[str, Any]] = None
    idx = 0
    while idx < len(cleaned):
        brace_pos = cleaned.find("{", idx)
        if brace_pos == -1:
            break
        try:
            obj, end_pos = decoder.raw_decode(cleaned, brace_pos)
            if isinstance(obj, dict):
                if "digital_m3" in obj:
                    return obj
                if first_dict is None:
                    first_dict = obj
            idx = max(brace_pos + 1, end_pos)
        except json.JSONDecodeError:
            idx = brace_pos + 1

    if first_dict is not None:
        return first_dict
    raise ValueError(f"No JSON object found in LLM response: {raw_text!r}")


_STRICT_INT_STR_RE = re.compile(r"^\s*\d+\s*$")


def _parse_strict_int(value: Any, field_name: str) -> int:
    """Parses a JSON integer strictly, rejecting booleans and floats (no silent truncation)."""
    if isinstance(value, bool):
        raise ValueError(f"Invalid boolean value for {field_name}: {value!r}")
    if isinstance(value, int):
        return value
    if isinstance(value, str) and _STRICT_INT_STR_RE.match(value):
        return int(value.strip())
    raise ValueError(f"Expected integer for {field_name}, got {value!r}")


def parse_llm_json_response(
    raw_text: str, previous_reading_m3: Optional[float] = None
) -> OCRReadingResult:
    payload = _extract_json_object(raw_text)
    confidence = str(payload.get("confidence", "high")).strip().lower()
    if confidence not in ("high", "medium", "low", "unreadable"):
        confidence = "medium"

    visual_notes_raw = payload.get("visual_notes")
    visual_notes = str(visual_notes_raw).strip() if visual_notes_raw else None

    if confidence == "unreadable" and any(
        payload.get(k) is None for k in ("digital_m3", "pointer_01", "pointer_001")
    ):
        fallback_val = float(previous_reading_m3) if previous_reading_m3 is not None else 0.0
        fb_dig, fb_p01, fb_p001, fb_p0001 = decompose_reading_m3(fallback_val)
        return OCRReadingResult(
            digital_m3=fb_dig,
            pointer_01=fb_p01,
            pointer_001=fb_p001,
            reading_m3=round(fallback_val, 3),
            confidence="unreadable",
            raw_response=raw_text,
            pointer_0001=fb_p0001,
            visual_notes=visual_notes,
        )

    digital_m3 = _parse_strict_int(payload.get("digital_m3"), "digital_m3")
    pointer_01 = _parse_strict_int(payload.get("pointer_01"), "pointer_01")
    raw_p001 = payload.get("pointer_001", 0)
    pointer_001 = _parse_strict_int(raw_p001, "pointer_001")
    raw_p0001 = payload.get("pointer_0001")
    parsed_p0001: Optional[int] = (
        None if raw_p0001 is None else _parse_strict_int(raw_p0001, "pointer_0001")
    )

    dial_01_pos = _parse_optional_dial_pos(payload.get("dial_01_pos"))
    dial_001_pos = _parse_optional_dial_pos(payload.get("dial_001_pos"))
    dial_0001_pos = _parse_optional_dial_pos(payload.get("dial_0001_pos"))

    if (
        not (0 <= pointer_01 <= 9)
        or not (0 <= pointer_001 <= 9)
        or (parsed_p0001 is not None and not (0 <= parsed_p0001 <= 9))
        or digital_m3 < 0
    ):
        raise ValueError(f"Out-of-range meter components in LLM JSON: {payload}")

    reconciled_p01, reconciled_p001, reconciled_p0001, gear_conflict = (
        reconcile_subdial_phases(
            pointer_01=pointer_01,
            pointer_001=pointer_001,
            pointer_0001=parsed_p0001,
            dial_01_pos=dial_01_pos,
            dial_001_pos=dial_001_pos,
            dial_0001_pos=dial_0001_pos,
        )
    )

    reading_m3 = reconcile_meter_reading(
        digital_m3=digital_m3,
        pointer_01=reconciled_p01,
        pointer_001=reconciled_p001,
        previous_reading_m3=previous_reading_m3,
        pointer_0001=reconciled_p0001,
    )
    final_digital, final_p01, final_p001, final_p0001 = decompose_reading_m3(reading_m3)

    return OCRReadingResult(
        digital_m3=final_digital,
        pointer_01=final_p01,
        pointer_001=final_p001,
        reading_m3=reading_m3,
        confidence=confidence,
        raw_response=raw_text,
        pointer_0001=final_p0001,
        visual_notes=visual_notes,
        dial_01_pos=dial_01_pos,
        dial_001_pos=dial_001_pos,
        dial_0001_pos=dial_0001_pos,
        gear_conflict=gear_conflict,
    )


def _is_azure_endpoint(url: str) -> bool:
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return host == "azure.com" or host.endswith(".azure.com")


def _is_openai_endpoint(url: str) -> bool:
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return host == "api.openai.com" or host.endswith(".openai.com")


def _uses_reasoning_chat_params(model: str) -> bool:
    """
    Returns True for OpenAI/Azure reasoning & GPT-5/6 family models (e.g. gpt-6.1-terra,
    gpt-5*, o1*, o3*, o4*) that require `max_completion_tokens` and reject `temperature=0.0`.
    """
    m = model.strip().lower()
    return bool(re.match(r"^(gpt-5|gpt-6|o1|o3|o4)", m)) or "terra" in m


class VisionOCRClient:
    """Single-call Azure AI Foundry / OpenAI / DashScope Qwen-VL compatible Vision OCR client."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _build_request(
        self,
        processed_jpeg: bytes,
        previous_reading_m3: Optional[float] = None,
        verification_hint: Optional[str] = None,
    ) -> Tuple[str, Dict[str, str], Dict[str, Any]]:
        url = normalize_llm_base_url(self.settings.llm_base_url)
        b64_img = base64.b64encode(processed_jpeg).decode("ascii")
        prompt = build_single_call_prompt(
            previous_reading_m3, verification_hint=verification_hint
        )

        image_url_obj: Dict[str, Any] = {"url": f"data:image/jpeg;base64,{b64_img}"}
        if self.settings.llm_image_detail:
            image_url_obj["detail"] = self.settings.llm_image_detail

        request_body: Dict[str, Any] = {
            "model": self.settings.llm_model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": image_url_obj},
                    ],
                }
            ],
        }

        if _uses_reasoning_chat_params(self.settings.llm_model):
            request_body["max_completion_tokens"] = self.settings.llm_max_completion_tokens
            request_body["response_format"] = {"type": "json_object"}
            if self.settings.llm_reasoning_effort:
                request_body["reasoning_effort"] = self.settings.llm_reasoning_effort
        else:
            request_body["temperature"] = 0.0
            request_body["max_tokens"] = min(self.settings.llm_max_completion_tokens, 512)
            if _is_azure_endpoint(url) or _is_openai_endpoint(url):
                request_body["response_format"] = {"type": "json_object"}

        headers: Dict[str, str] = {"Content-Type": "application/json"}
        if _is_azure_endpoint(url):
            headers["api-key"] = self.settings.llm_api_key
        else:
            headers["Authorization"] = f"Bearer {self.settings.llm_api_key}"

        return url, headers, request_body

    async def read_meter_image(
        self,
        processed_jpeg: bytes,
        previous_reading_m3: Optional[float] = None,
        verification_hint: Optional[str] = None,
        deadline_monotonic: Optional[float] = None,
    ) -> OCRReadingResult:
        if not self.settings.llm_api_key:
            raise RuntimeError(
                "LLM API key is not configured. Set OPENAI_API_KEY (or LLM_API_KEY) in backend/.env or environment."
            )

        url, headers, request_body = self._build_request(
            processed_jpeg=processed_jpeg,
            previous_reading_m3=previous_reading_m3,
            verification_hint=verification_hint,
        )

        def _do_post() -> dict:
            max_attempts = 1 + max(0, int(getattr(self.settings, "llm_transient_retries", 1)))
            active_body = dict(request_body)
            stripped_reasoning_effort = False
            last_exc: Optional[Exception] = None
            attempt = 0
            while attempt < max_attempts:
                attempt += 1
                encoded = json.dumps(active_body).encode("utf-8")
                req_timeout = float(self.settings.llm_timeout_seconds)
                if deadline_monotonic is not None:
                    remaining = deadline_monotonic - time.monotonic()
                    if remaining < 2.0:
                        raise RuntimeError(
                            f"Vision LLM total time budget exhausted before attempt {attempt}"
                        )
                    req_timeout = min(req_timeout, remaining)

                req = urllib.request.Request(
                    url,
                    data=encoded,
                    headers=headers,
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(req, timeout=req_timeout) as resp:
                        return json.loads(resp.read().decode("utf-8"))
                except urllib.error.HTTPError as exc:
                    raw_err_body = exc.read().decode("utf-8", errors="replace")
                    safe_err_body = redact_sensitive_text(
                        raw_err_body, (self.settings.llm_api_key,)
                    )
                    # If an endpoint rejects `reasoning_effort`, gracefully drop it and retry once
                    if (
                        exc.code == 400
                        and not stripped_reasoning_effort
                        and "reasoning_effort" in active_body
                        and "reasoning_effort" in raw_err_body.lower()
                    ):
                        logger.warning(
                            "Vision LLM endpoint rejected reasoning_effort=%r; retrying without it.",
                            active_body.get("reasoning_effort"),
                        )
                        active_body.pop("reasoning_effort", None)
                        stripped_reasoning_effort = True
                        attempt -= 1
                        continue

                    err = RuntimeError(f"Vision LLM error ({exc.code}): {safe_err_body}")
                    can_retry = (
                        exc.code in TRANSIENT_HTTP_STATUS_CODES
                        and attempt < max_attempts
                        and (deadline_monotonic is None or (deadline_monotonic - time.monotonic()) >= 4.0)
                    )
                    if can_retry:
                        logger.warning(
                            "Vision LLM transient HTTP %d (attempt %d/%d); retrying in 1.5s...",
                            exc.code,
                            attempt,
                            max_attempts,
                        )
                        last_exc = err
                        time.sleep(1.5)
                        continue
                    raise err from exc
                except (urllib.error.URLError, TimeoutError, OSError) as exc:
                    can_retry = (
                        attempt < max_attempts
                        and (deadline_monotonic is None or (deadline_monotonic - time.monotonic()) >= 4.0)
                    )
                    if can_retry:
                        logger.warning(
                            "Vision LLM network/timeout error (attempt %d/%d): %s; retrying in 1.5s...",
                            attempt,
                            max_attempts,
                            exc,
                        )
                        last_exc = exc
                        time.sleep(1.5)
                        continue
                    raise RuntimeError(f"Vision LLM request failed: {exc}") from exc
            raise RuntimeError(f"Vision LLM request failed: {last_exc}")

        data = await asyncio.to_thread(_do_post)
        usage = data.get("usage")
        if isinstance(usage, dict):
            comp_details = usage.get("completion_tokens_details")
            reasoning_toks = (
                comp_details.get("reasoning_tokens")
                if isinstance(comp_details, dict)
                else None
            )
            logger.info(
                "Vision LLM usage (%s): prompt=%s completion=%s reasoning=%s total=%s",
                self.settings.llm_model,
                usage.get("prompt_tokens"),
                usage.get("completion_tokens"),
                reasoning_toks,
                usage.get("total_tokens"),
            )
        try:
            choice = data["choices"][0]
            content = choice["message"].get("content")
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(f"Unexpected Vision LLM response format: {data}") from exc

        if not content or not isinstance(content, str):
            finish_reason = choice.get("finish_reason")
            raise RuntimeError(
                f"Vision LLM returned empty content (finish_reason={finish_reason!r}): {data}"
            )

        return parse_llm_json_response(content, previous_reading_m3=previous_reading_m3)
