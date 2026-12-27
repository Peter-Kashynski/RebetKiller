from __future__ import annotations

from typing import Any

from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot
from src.vision.cards import street_from_board_count

_CAP = 500.0


def snapshot_from_dom(dom: dict[str, Any] | None) -> HandSnapshot:
    """Build HandSnapshot from CDP DOM payload only (no vision)."""
    if not dom or not dom.get("ok"):
        return _empty_snapshot(dom_ok=False)

    board_cards = _card_list(dom.get("board_cards"))
    board_dom = _int(dom.get("board_card_count"), default=0)
    # Hidden show/muck slots can report a count with no readable cards — trust the card list.
    if len(board_cards) == 0:
        board = 0
    elif board_dom > 0:
        board = min(board_dom, len(board_cards))
    else:
        board = len(board_cards)
    street = dom.get("street")
    if not isinstance(street, str) or not street:
        street = street_from_board_count(board)
    elif len(board_cards) == 0:
        street = street_from_board_count(board)

    pot_center = _float(dom.get("pot_center"))
    if pot_center is None:
        pot_center = _float(dom.get("pot_displayed"))
    pot_effective = _float(dom.get("pot_effective"))
    if pot_effective is None:
        pot_effective = _float(dom.get("pot"))
    pot = pot_effective if pot_effective is not None else pot_center
    pot_displayed = pot_center if pot_center is not None else pot_effective

    check_call_mode = dom.get("check_call_mode")
    if check_call_mode not in ("check", "call"):
        check_call_mode = None

    to_call = _float(dom.get("to_call"))
    if to_call is not None and (to_call <= 0 or to_call > _CAP):
        to_call = None

    labels_raw = dom.get("action_labels")
    labels = (
        [str(x).upper() for x in labels_raw]
        if isinstance(labels_raw, list)
        else []
    )

    hero_to_act = bool(dom.get("hero_to_act"))
    hero_street_bet = _float(dom.get("hero_street_bet"))
    hero_folded = bool(dom.get("hero_folded"))
    opponent_folded = bool(dom.get("opponent_folded"))
    hero_checked = bool(dom.get("hero_checked"))
    opponent_checked = bool(dom.get("opponent_checked"))
    hero_hole_cards = _card_list(dom.get("hero_hole_cards"))
    opponent_hole_cards = _card_list(dom.get("opponent_hole_cards"))
    if board == 0:
        board_cards = []
    elif len(board_cards) > board:
        board_cards = board_cards[:board]

    opponent_bet = to_call if check_call_mode == "call" and to_call is not None else None

    conf = {
        "dom": 1.0,
        "pot_dom": 1.0 if pot is not None else 0.0,
        "hero_turn_dom": 1.0 if hero_to_act else 0.0,
        "to_call_dom": 1.0 if to_call is not None else 0.0,
        "board_dom": 1.0 if board > 0 else 0.3,
        "board_cards_dom": 1.0 if len(board_cards) == board and board > 0 else 0.0,
        "hero_hole_dom": 1.0 if len(hero_hole_cards) >= 2 else 0.0,
    }

    preset_fracs = dom.get("bet_presets")
    presets = (
        [str(x) for x in preset_fracs] if isinstance(preset_fracs, list) else []
    )
    preset_amts_raw = dom.get("bet_preset_amounts")
    preset_amts: list[float | None] = []
    if isinstance(preset_amts_raw, list):
        for x in preset_amts_raw:
            preset_amts.append(_float(x))
    preset_count = _int(dom.get("bet_preset_count"), default=len(presets))

    seats = _parse_seats(dom.get("seats"))
    occupied_count = _int(dom.get("occupied_seat_count"), default=0)
    if occupied_count == 0 and seats:
        occupied_count = sum(1 for s in seats.values() if s.occupied)
    acting_seat = dom.get("acting_seat_anchor")
    if acting_seat is not None:
        acting_seat = str(acting_seat)

    showdown_payout = bool(dom.get("showdown_payout_visible"))
    showdown_winner = dom.get("showdown_winner_anchor")
    if showdown_winner is not None:
        showdown_winner = str(showdown_winner)
    showdown_pot_award = _float(dom.get("showdown_pot_award"))

    return HandSnapshot(
        street=street,
        board_card_count=board,
        pot=pot,
        pot_displayed=pot_displayed,
        pot_raw=pot,
        to_call=to_call,
        opponent_bet=opponent_bet,
        hero_to_act=hero_to_act,
        action_labels=labels,
        check_call_mode=check_call_mode,
        bet_preset_count=preset_count,
        bet_presets=presets,
        bet_preset_amounts=preset_amts,
        hero_street_bet=hero_street_bet,
        hero_folded=hero_folded,
        opponent_folded=opponent_folded,
        hero_checked=hero_checked,
        opponent_checked=opponent_checked,
        board_cards=board_cards,
        hero_hole_cards=hero_hole_cards,
        opponent_hole_cards=opponent_hole_cards,
        seats=seats,
        occupied_seat_count=occupied_count,
        acting_seat_anchor=acting_seat,
        showdown_payout_visible=showdown_payout,
        showdown_winner_anchor=showdown_winner,
        showdown_pot_award=showdown_pot_award,
        confidence=conf,
    )


def _empty_snapshot(*, dom_ok: bool) -> HandSnapshot:
    return HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=None,
        hero_to_act=False,
        action_labels=[],
        check_call_mode=None,
        confidence={"dom": 0.0 if not dom_ok else 0.2},
    )


def _float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _card_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    out: list[str] = []
    for item in value:
        if item is None:
            continue
        s = str(item).strip()
        if s:
            out.append(s)
    return out


def _int(value: Any, *, default: int) -> int:
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _optional_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _parse_seats(raw: Any) -> dict[str, SeatSnapshot]:
    if not isinstance(raw, dict):
        return {}
    out: dict[str, SeatSnapshot] = {}
    for anchor, item in raw.items():
        if not isinstance(item, dict):
            continue
        key = str(item.get("anchor", anchor))
        stack = _float(item.get("stack"))
        away = bool(item.get("away"))
        occupied = bool(item.get("occupied")) and not away
        if occupied and stack is None:
            occupied = False
        if away:
            occupied = False
            stack = None
        elif stack is not None and not occupied:
            occupied = True
        name = item.get("name")
        hands_won = item.get("hands_won")
        hands_played = item.get("hands_played")
        out[key] = SeatSnapshot(
            anchor=key,
            occupied=occupied,
            stack=stack,
            pot_award=_float(item.get("pot_award")),
            street_bet=_float(item.get("street_bet")),
            folded=bool(item.get("folded")),
            checked=bool(item.get("checked")),
            hole_cards=_card_list(item.get("hole_cards")),
            acting=bool(item.get("acting")),
            is_hero=bool(item.get("is_hero")),
            name=str(name).strip() if name else None,
            away=away,
            hands_won=_optional_int(hands_won),
            hands_played=_optional_int(hands_played),
        )
    return out