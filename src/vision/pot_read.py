from __future__ import annotations

import cv2
import numpy as np

from src.config import SiteConfig
from src.vision.ocr import read_button_text, read_number_from_roi, tesseract_available
from src.vision.regions import crop_region


def read_pot_displayed(frame_bgr: np.ndarray, cfg: SiteConfig) -> float | None:
    """OCR the pot total shown on the table (may lag behind when facing a bet)."""
    roi = crop_region(frame_bgr, cfg.region("pot"))
    if roi.size == 0:
        return None

    pot_max = float(cfg.vision.get("pot_max_plausible", 0))
    value = _read_pot_roi(roi)
    if value is not None and pot_max > 0 and value > pot_max:
        return None
    return value


def resolve_pot(
    *,
    pot_displayed: float | None,
    check_call_mode: str | None,
    to_call: float | None,
    bet_preset_amounts: list[float | None],
    true_pot_from_presets: float | None = None,
) -> float | None:
    """
    Best estimate of true pot for game state. Prefer green 100% button OCR;
    center felt label may lag when villain bets.
    """
    if check_call_mode == "call" and true_pot_from_presets is not None:
        return true_pot_from_presets

    if true_pot_from_presets is not None:
        if pot_displayed is not None and pot_displayed > 0:
            drift = abs(true_pot_from_presets - pot_displayed) / pot_displayed
            if drift > 0.5:
                return pot_displayed
        return true_pot_from_presets

    if bet_preset_amounts:
        full_pot = bet_preset_amounts[-1]
        if full_pot is not None:
            return full_pot

    return pot_displayed


def _read_pot_roi(roi_bgr: np.ndarray) -> float | None:
    if not tesseract_available():
        return None

    value = read_number_from_roi(roi_bgr)
    if _plausible_pot(value):
        return value

    text = read_button_text(roi_bgr)
    value = _parse_loose_number(text)
    if _plausible_pot(value):
        return value

    gray = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2GRAY)
    scaled = cv2.resize(gray, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
    for thresh in (140, 160, 180):
        _, binary = cv2.threshold(scaled, thresh, 255, cv2.THRESH_BINARY)
        value = _parse_loose_number(read_button_text(cv2.cvtColor(binary, cv2.COLOR_GRAY2BGR)))
        if _plausible_pot(value):
            return value
    return None


def _parse_loose_number(text: str) -> float | None:
    if not text:
        return None
    cleaned = "".join(ch if ch.isdigit() or ch == "." else " " for ch in text.upper())
    for token in cleaned.split():
        try:
            return float(token)
        except ValueError:
            continue
    return None


def _plausible_pot(value: float | None) -> bool:
    return value is not None and 0 < value <= 10_000