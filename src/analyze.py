from __future__ import annotations

import numpy as np

from src.config import SiteConfig
from src.state.hand_state import HandSnapshot
from src.vision.bet_presets import (
    complete_preset_amounts,
    detect_bet_presets,
    true_pot_from_preset_amounts,
)
from src.vision.cards import count_board_cards, street_from_board_count
from src.vision.hero_turn import detect_hero_to_act
from src.vision.ocr import (
    _labels_from_text,
    parse_action_bar_check_call,
    read_action_bar_text,
    read_middle_action_amount,
    tesseract_available,
)
from src.vision.pot_read import read_pot_displayed, resolve_pot
from src.vision.regions import crop_region


def analyze_frame(frame: np.ndarray, cfg: SiteConfig) -> HandSnapshot:
    board_roi = crop_region(frame, cfg.region("board"))
    board_count = count_board_cards(board_roi, cfg)
    street = street_from_board_count(board_count)

    hero_to_act, labels = detect_hero_to_act(frame, cfg)
    preset_count, preset_fractions, preset_amounts, preset_conf = detect_bet_presets(frame, cfg)
    labels = _ensure_bet_raise_labels(labels, preset_count)

    action_bar_bgr = crop_region(frame, cfg.region("action_bar"))
    bar_text = read_action_bar_text(action_bar_bgr) if action_bar_bgr.size else ""
    bar_labels = _labels_from_text(bar_text)
    if bar_labels:
        labels = _merge_bar_labels(labels, bar_labels)

    check_roi = crop_region(frame, cfg.region("button_check_call"))
    middle_mode, middle_to_call_raw = read_middle_action_amount(check_roi)
    bar_mode, bar_to_call_raw = parse_action_bar_check_call(bar_text)
    middle_to_call = _sanitize_to_call(middle_to_call_raw, cfg)
    bar_to_call = _sanitize_to_call(bar_to_call_raw, cfg)
    check_call, to_call = _resolve_check_call_mode(
        middle_mode=middle_mode,
        middle_to_call=middle_to_call,
        bar_mode=bar_mode,
        bar_to_call=bar_to_call,
        labels=labels,
        hero_to_act=hero_to_act,
    )
    labels = _apply_check_call_to_labels(labels, check_call)

    pot_displayed = read_pot_displayed(frame, cfg)
    raw_true_pot = true_pot_from_preset_amounts(preset_amounts)
    preset_amounts = complete_preset_amounts(preset_fractions, preset_amounts)
    true_pot = true_pot_from_preset_amounts(preset_amounts) or raw_true_pot
    pot = resolve_pot(
        pot_displayed=pot_displayed,
        check_call_mode=check_call,
        to_call=to_call,
        bet_preset_amounts=preset_amounts,
        true_pot_from_presets=true_pot,
    )

    opponent_bet = to_call if check_call == "call" and to_call is not None else None

    pot_conf = 0.0
    if true_pot is not None and preset_count >= 2:
        pot_conf = 0.95 if preset_count == 4 else 0.75
    elif pot is not None and tesseract_available() and pot_displayed is not None:
        pot_conf = 1.0
    elif pot is not None:
        pot_conf = 0.35

    confidence = {
        "pot_ocr": pot_conf,
        "board_cards": min(1.0, board_count / 5.0) if board_count else 0.3,
        "hero_turn": 1.0 if hero_to_act else 0.0,
        "bet_presets": preset_conf,
        "to_call": 1.0 if to_call is not None else (0.5 if check_call == "check" else 0.0),
    }

    return HandSnapshot(
        street=street,
        board_card_count=board_count,
        pot=pot,
        pot_displayed=pot_displayed,
        to_call=to_call,
        opponent_bet=opponent_bet,
        hero_to_act=hero_to_act,
        action_labels=labels,
        check_call_mode=check_call,
        bet_preset_count=preset_count,
        bet_presets=list(preset_fractions),
        bet_preset_amounts=list(preset_amounts),
        confidence=confidence,
    )


def _sanitize_to_call(to_call: float | None, cfg: SiteConfig) -> float | None:
    if to_call is None:
        return None
    cap = float(cfg.vision.get("pot_max_plausible", 500))
    if to_call <= 0 or to_call > cap:
        return None
    return to_call


def _ensure_bet_raise_labels(labels: list[str], preset_count: int) -> list[str]:
    if preset_count < 1:
        return labels
    merged = list(labels)
    if preset_count >= 2 and "BET" not in merged and "RAISE" not in merged:
        merged.append("BET")
    return merged


def _merge_bar_labels(labels: list[str], bar_labels: list[str]) -> list[str]:
    order = ["FOLD", "CHECK", "CALL", "BET", "RAISE", "ALL_IN"]
    seen = set(labels)
    merged = list(labels)
    for label in bar_labels:
        if label not in seen:
            seen.add(label)
            merged.append(label)
    return sorted(merged, key=lambda x: order.index(x) if x in order else 99)


def _resolve_check_call_mode(
    *,
    middle_mode: str | None,
    middle_to_call: float | None,
    bar_mode: str | None,
    bar_to_call: float | None,
    labels: list[str],
    hero_to_act: bool,
) -> tuple[str | None, float | None]:
    upper = {x.upper() for x in labels}
    to_call = middle_to_call if middle_to_call is not None else bar_to_call

    if bar_mode == "call" or middle_mode == "call" or "CALL" in upper:
        return "call", to_call

    # Postflop facing a bet: right action is RAISE (not BET); middle should be CALL.
    if hero_to_act and "RAISE" in upper:
        return "call", to_call

    if bar_mode == "check" or middle_mode == "check":
        return "check", None
    if "CHECK" in upper and "RAISE" not in upper and "CALL" not in upper:
        return "check", None
    return None, to_call


def _apply_check_call_to_labels(labels: list[str], check_call: str | None) -> list[str]:
    if check_call is None:
        return labels
    stripped = [l for l in labels if l not in ("CHECK", "CALL")]
    if check_call == "call":
        stripped.append("CALL")
    elif check_call == "check":
        stripped.append("CHECK")
    order = ["FOLD", "CHECK", "CALL", "BET", "RAISE", "ALL_IN"]
    return sorted(stripped, key=lambda x: order.index(x) if x in order else 99)