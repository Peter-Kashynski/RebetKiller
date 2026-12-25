from __future__ import annotations

from typing import Any

from src.state.hand_state import HandSnapshot
from src.vision.cards import street_from_board_count


def merge_vision_dom(vision: HandSnapshot, dom: dict[str, Any] | None) -> HandSnapshot:
    """
    Vision stays fallback for board/street when DOM has no community cards;
    DOM overrides pot, hero turn, call/check, and board when board_card_count is set.
    """
    if not dom or not dom.get("ok"):
        return vision

    conf = dict(vision.confidence)
    pot = vision.pot
    pot_displayed = vision.pot_displayed
    hero_to_act = vision.hero_to_act
    check_call_mode = vision.check_call_mode
    to_call = vision.to_call
    opponent_bet = vision.opponent_bet
    action_labels = list(vision.action_labels)

    if dom.get("pot") is not None or dom.get("pot_effective") is not None:
        try:
            pot = float(
                dom.get("pot_effective")
                if dom.get("pot_effective") is not None
                else dom["pot"]
            )
        except (TypeError, ValueError, KeyError):
            pot = vision.pot
        else:
            center = dom.get("pot_center", dom.get("pot_displayed"))
            pot_displayed = float(center) if center is not None else pot
            conf["pot_dom"] = 1.0
            conf["pot_ocr"] = max(conf.get("pot_ocr", 0.0), 0.9)

    if "hero_to_act" in dom and dom.get("player_tcm_color"):
        hero_to_act = bool(dom["hero_to_act"])
        conf["hero_turn_dom"] = 1.0
        conf["hero_turn"] = 1.0 if hero_to_act else 0.0

    if dom.get("check_call_mode") in ("check", "call"):
        check_call_mode = str(dom["check_call_mode"])
        conf["check_call_dom"] = 1.0

    if dom.get("to_call") is not None:
        try:
            to_call = float(dom["to_call"])
            conf["to_call_dom"] = 1.0
        except (TypeError, ValueError):
            pass

    if check_call_mode == "call" and to_call is not None:
        opponent_bet = to_call
    elif check_call_mode == "check":
        opponent_bet = None
        to_call = None

    dom_labels = dom.get("action_labels")
    if isinstance(dom_labels, list) and dom_labels:
        action_labels = [str(x).upper() for x in dom_labels]

    street = vision.street
    board_card_count = vision.board_card_count
    if dom.get("board_card_count") is not None:
        try:
            dom_board = int(dom["board_card_count"])
        except (TypeError, ValueError):
            dom_board = None
        if dom_board is not None and dom_board >= 0:
            board_card_count = dom_board
            street = street_from_board_count(dom_board)
            conf["board_dom"] = 1.0 if dom_board > 0 else 0.3
            conf["board_cards"] = 1.0 if dom_board > 0 else conf.get("board_cards", 0.3)

    return HandSnapshot(
        street=street,
        board_card_count=board_card_count,
        pot=pot,
        pot_displayed=pot_displayed,
        to_call=to_call,
        opponent_bet=opponent_bet,
        hero_to_act=hero_to_act,
        action_labels=action_labels,
        check_call_mode=check_call_mode,
        bet_preset_count=vision.bet_preset_count,
        bet_presets=list(vision.bet_presets),
        bet_preset_amounts=list(vision.bet_preset_amounts),
        confidence=conf,
    )