from __future__ import annotations

import math
import re

import cv2
import numpy as np

from src.config import SiteConfig
from src.vision.ocr import read_button_text, read_number_from_roi
from src.vision.regions import crop_region

_PERCENT_IGNORE = frozenset({33, 50, 75, 100})

_DEFAULT_FRACTIONS = ("1/3", "1/2", "3/4", "pot")
_PERCENT_BY_SLOT = (33, 50, 75, 100)


def detect_bet_presets(
    frame_bgr: np.ndarray, cfg: SiteConfig
) -> tuple[int, list[str], list[float | None], float]:
    """
    ReBet shows four green quick-bet buttons (33/50/75/100% pot) postflop,
    or four green RAISE presets when facing a bet. Returns count, fraction labels, confidence.
    """
    try:
        region = cfg.region("bet_presets")
    except KeyError:
        return 0, [], [], 0.0

    roi = crop_region(frame_bgr, region)
    if roi.size == 0:
        return 0, [], [], 0.0

    fractions_cfg = tuple(cfg.vision.get("bet_preset_fractions", _DEFAULT_FRACTIONS))
    if len(fractions_cfg) != 4:
        fractions_cfg = _DEFAULT_FRACTIONS

    min_green = float(cfg.vision.get("bet_preset_min_green_score", 0.12))
    slots = 4
    slot_w = max(roi.shape[1] // slots, 1)
    visible: list[str] = []
    amounts: list[float | None] = []

    for i in range(slots):
        x0 = i * slot_w
        x1 = roi.shape[1] if i == slots - 1 else (i + 1) * slot_w
        slot = roi[:, x0:x1]
        green = _green_score(slot)
        text = read_button_text(slot)
        if _slot_is_preset(green, text, min_green=min_green):
            visible.append(fractions_cfg[i])
            amounts.append(_chip_amount_from_slot(slot, text))

    count = len(visible)
    if count == 4:
        conf = 1.0
    elif count >= 2:
        conf = 0.6 + 0.1 * count
    elif count == 1:
        conf = 0.35
    else:
        conf = 0.0
    return count, visible, amounts, conf


_MULT_BY_FRACTION = {"1/3": 1 / 3, "1/2": 0.5, "3/4": 0.75, "pot": 1.0}


def true_pot_from_preset_amounts(amounts: list[float | None]) -> float | None:
    """ReBet sizes green buttons from the real pot; 100% chip matches true pot."""
    if not amounts:
        return None
    if len(amounts) >= 4 and amounts[3] is not None:
        return amounts[3]
    if len(amounts) >= 3 and amounts[2] is not None:
        return float(math.ceil(amounts[2] / _MULT_BY_FRACTION["3/4"]))
    if len(amounts) >= 2 and amounts[1] is not None:
        return float(math.ceil(amounts[1] / _MULT_BY_FRACTION["1/2"]))
    return None


def complete_preset_amounts(
    fractions: list[str],
    ocr_amounts: list[float | None],
) -> list[float | None]:
    """Keep OCR chip sizes; fill gaps from 100% preset (true pot), not center pot OCR."""
    true_pot = true_pot_from_preset_amounts(ocr_amounts)
    merged: list[float | None] = []
    for i, frac in enumerate(fractions):
        ocr = ocr_amounts[i] if i < len(ocr_amounts) else None
        expected = (
            float(math.ceil(true_pot * _MULT_BY_FRACTION[frac]))
            if true_pot is not None and frac in _MULT_BY_FRACTION
            else None
        )
        if ocr is not None and expected is not None:
            tolerance = max(1.0, true_pot * 0.45)
            merged.append(ocr if abs(ocr - expected) <= tolerance else expected)
        elif ocr is not None:
            merged.append(ocr)
        else:
            merged.append(expected)
    return merged


def merge_preset_amounts_with_pot(
    fractions: list[str],
    ocr_amounts: list[float | None],
    *,
    pot: float | None,
) -> list[float | None]:
    """Deprecated alias: presets drive amounts, not the center pot label."""
    _ = pot
    return complete_preset_amounts(fractions, ocr_amounts)


def _chip_amount_from_slot(slot_bgr: np.ndarray, text: str) -> float | None:
    from_text = _chip_amount_from_slot_text(text)
    if from_text is not None:
        return from_text

    h, w = slot_bgr.shape[:2]
    if w < 8:
        return None
    right = slot_bgr[:, int(w * 0.45) :]
    bottom = slot_bgr[int(h * 0.35) :, :]
    for roi in (right, bottom, slot_bgr):
        value = read_number_from_roi(roi)
        if value is not None and value not in _PERCENT_IGNORE and 0 < value <= 500:
            return value
    return None


def _chip_amount_from_slot_text(text: str) -> float | None:
    nums: list[float] = []
    for match in re.finditer(r"\d+(?:\.\d+)?", text):
        val = float(match.group(0))
        if val in _PERCENT_IGNORE:
            continue
        if 0 < val <= 500:
            nums.append(val)
    if not nums:
        return None
    return nums[-1]


def _green_score(roi_bgr: np.ndarray) -> float:
    hsv = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2HSV)
    green = cv2.inRange(hsv, (35, 50, 70), (90, 255, 255))
    return float(np.count_nonzero(green)) / float(green.size)


def _slot_is_preset(green_score: float, text: str, *, min_green: float) -> bool:
    upper = text.upper().replace("\n", " ")
    if "BET" in upper or "RAISE" in upper:
        return green_score >= min_green * 0.7
    for pct in _PERCENT_BY_SLOT:
        if re.search(rf"\b{pct}\b", upper) or f"{pct}%" in upper:
            return True
    return green_score >= max(min_green, 0.18)