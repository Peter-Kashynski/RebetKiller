from __future__ import annotations

import cv2
import numpy as np

from src.config import SiteConfig
from src.vision.ocr import (
    _labels_from_text,
    read_action_bar_text,
    read_action_labels,
    read_button_text,
    read_middle_action_amount,
)
from src.vision.regions import crop_region


def detect_hero_to_act(frame_bgr: np.ndarray, cfg: SiteConfig) -> tuple[bool, list[str]]:
    """
    Hero acts when: orange ring on avatar + FOLD / CHECK|CALL / BET|RAISE.
    Not hero when: gray 'CHECK OR FOLD' wait UI only (no full action row).
    """
    action_bar_bgr = crop_region(frame_bgr, cfg.region("action_bar"))
    bar_text = read_action_bar_text(action_bar_bgr) if action_bar_bgr.size else ""
    labels = _merge_action_labels(
        read_action_labels(action_bar_bgr),
        _read_button_row_labels(frame_bgr, cfg),
        _infer_labels_from_button_colors(frame_bgr, cfg),
    )

    fold_roi = crop_region(frame_bgr, cfg.region("button_fold"))
    check_roi = crop_region(frame_bgr, cfg.region("button_check_call"))
    raise_roi = crop_region(frame_bgr, cfg.region("button_bet_raise"))
    fold_score = _button_color_score(fold_roi, include_red=True)
    check_score = max(_button_color_score(check_roi), _orange_button_score(check_roi))
    raise_score = _button_color_score(raise_roi)
    min_score = float(cfg.vision.get("hero_turn_min_button_score", 0.04))

    scores = [fold_score, check_score, raise_score]
    buttons_hit = sum(s >= min_score for s in scores)
    three_button_bar = buttons_hit >= 3
    two_button_bar = buttons_hit >= 2 and max(scores) >= min_score
    bet_bar_visible = raise_score >= min_score and (
        check_score >= min_score * 0.85 or fold_score >= min_score * 0.85
    )
    ocr_action = any(l in labels for l in ("FOLD", "CHECK", "CALL", "BET", "RAISE"))
    orange_ring = _hero_orange_ring(frame_bgr, cfg)

    if _is_wait_check_or_fold_only(bar_text, labels, buttons_hit=buttons_hit):
        return False, labels
    if ocr_action and (three_button_bar or two_button_bar or bet_bar_visible or orange_ring):
        return True, labels
    if three_button_bar and (orange_ring or ocr_action):
        return True, labels
    if (two_button_bar or bet_bar_visible) and (orange_ring or ocr_action):
        return True, labels
    if bet_bar_visible and raise_score >= min_score:
        return True, labels
    return False, labels


def _is_wait_check_or_fold_only(
    bar_text: str, labels: list[str], *, buttons_hit: int = 0
) -> bool:
    if "CHECK OR FOLD" in bar_text.replace("_", " "):
        return True
    # Colored FOLD/CHECK/BET row — not the gray wait checkbox.
    if buttons_hit >= 2:
        return False
    if any(l in labels for l in ("BET", "RAISE", "CALL")):
        return False
    if buttons_hit == 0 and "FOLD" in labels and "CHECK" in labels:
        return True
    return False


def _hero_orange_ring(frame_bgr: np.ndarray, cfg: SiteConfig) -> bool:
    try:
        roi = crop_region(frame_bgr, cfg.region("hero_avatar"))
    except KeyError:
        return False
    if roi.size == 0:
        return False
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    orange = cv2.inRange(hsv, (8, 120, 120), (25, 255, 255))
    ratio = float(np.count_nonzero(orange)) / float(orange.size)
    return ratio >= float(cfg.vision.get("hero_orange_min_ratio", 0.02))


def _button_color_score(roi_bgr: np.ndarray, *, include_red: bool = False) -> float:
    if roi_bgr.size == 0:
        return 0.0
    hsv = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2HSV)
    blue = cv2.inRange(hsv, (90, 70, 70), (135, 255, 255))
    green = cv2.inRange(hsv, (35, 50, 70), (90, 255, 255))
    mask = blue | green
    if include_red:
        red = cv2.inRange(hsv, (0, 70, 70), (10, 255, 255))
        mask = mask | red
    return float(np.count_nonzero(mask)) / float(mask.size)


def classify_check_call_available(labels: list[str]) -> str | None:
    """
    Returns 'check', 'call', or None if we cannot tell from OCR.
    """
    if "CALL" in labels:
        return "call"
    if "CHECK" in labels:
        return "check"
    return None


def _merge_action_labels(*groups: list[str]) -> list[str]:
    order = ["FOLD", "CHECK", "CALL", "BET", "RAISE", "ALL_IN"]
    seen: set[str] = set()
    merged: list[str] = []
    for group in groups:
        for label in group:
            if label not in seen:
                seen.add(label)
                merged.append(label)
    return sorted(merged, key=lambda x: order.index(x) if x in order else 99)


def _read_button_row_labels(frame_bgr: np.ndarray, cfg: SiteConfig) -> list[str]:
    labels: list[str] = []
    for key in ("button_fold", "button_check_call", "button_bet_raise"):
        roi = crop_region(frame_bgr, cfg.region(key))
        if roi.size:
            labels.extend(_labels_from_text(read_button_text(roi)))
    return labels


def _infer_labels_from_button_colors(frame_bgr: np.ndarray, cfg: SiteConfig) -> list[str]:
    min_score = float(cfg.vision.get("hero_turn_min_button_score", 0.04))
    labels: list[str] = []
    fold_roi = crop_region(frame_bgr, cfg.region("button_fold"))
    check_roi = crop_region(frame_bgr, cfg.region("button_check_call"))
    bet_roi = crop_region(frame_bgr, cfg.region("button_bet_raise"))

    if _button_color_score(fold_roi, include_red=True) >= min_score:
        labels.append("FOLD")
    check_orange = _orange_button_score(check_roi)
    check_other = _button_color_score(check_roi)
    if check_orange >= min_score or check_other >= min_score:
        middle_mode, _ = read_middle_action_amount(check_roi)
        if middle_mode == "call":
            labels.append("CALL")
        elif middle_mode == "check":
            labels.append("CHECK")
        else:
            middle_text = read_button_text(check_roi)
            if "CALL" in middle_text:
                labels.append("CALL")
            elif "CHECK" in middle_text:
                labels.append("CHECK")
    if _button_color_score(bet_roi) >= min_score:
        bet_text = read_button_text(bet_roi)
        if "RAISE" in bet_text:
            labels.append("RAISE")
        else:
            labels.append("BET")
    return labels


def _orange_button_score(roi_bgr: np.ndarray) -> float:
    if roi_bgr.size == 0:
        return 0.0
    hsv = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2HSV)
    orange = cv2.inRange(hsv, (8, 100, 100), (25, 255, 255))
    return float(np.count_nonzero(orange)) / float(orange.size)