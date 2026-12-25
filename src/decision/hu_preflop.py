from __future__ import annotations

from src.decision.action import Action, ActionKind
from src.decision.pair_strategy import (
    _can_check,
    _facing_bet,
    decide_pair_strategy,
)
from src.poker.hole_cards import hole_cards_key
from src.poker.position_8max import infer_bb_size, voluntary_raise_present
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot
from src.strategy.hu_preflop_ranges import (
    bb_vs_limp_action,
    sb_should_open_raise,
)
from src.strategy.preflop_8max_ranges import facing_rfi_action
from src.strategy.sizing import THREE_BET_POT_PERCENT, preflop_open_to_bb


def _open_raise(snapshot: HandSnapshot, reason: str) -> Action:
    bb_size = infer_bb_size(snapshot)
    return Action(
        ActionKind.RAISE,
        reason,
        raise_to_bb=preflop_open_to_bb(snapshot, bb_size=bb_size),
    )


def _three_bet(reason: str) -> Action:
    return Action(ActionKind.RAISE, reason, raise_pot_percent=THREE_BET_POT_PERCENT)


def is_heads_up(snapshot: HandSnapshot) -> bool:
    """True only for a two-seat table (not 3+ handed with folds)."""
    occupied = [s for s in snapshot.seats.values() if s.occupied]
    if len(occupied) != 2:
        return False
    active = _active_seats(snapshot)
    return len(active) == 2


def _active_seats(snapshot: HandSnapshot) -> list[SeatSnapshot]:
    return [
        s
        for s in snapshot.seats.values()
        if s.occupied and not s.folded
    ]


def _infer_blind_role(snapshot: HandSnapshot) -> str | None:
    """Return 'sb' or 'bb' for hero in HU preflop (blind-posting heuristic)."""
    active = _active_seats(snapshot)
    if len(active) != 2:
        return None
    hero = next((s for s in active if s.is_hero), None)
    villain = next((s for s in active if not s.is_hero), None)
    if hero is None or villain is None:
        return None
    hb = hero.street_bet or 0.0
    vb = villain.street_bet or 0.0
    facing = _facing_bet(snapshot)
    bb_size = infer_bb_size(snapshot)
    raise_live = voluntary_raise_present(snapshot, bb_size=bb_size)

    # Blind post only — CALL UI to complete is not facing an open.
    if not raise_live:
        if hb + 0.01 < vb:
            return "sb"
        if hb > vb + 0.01:
            return "bb"
        if not facing:
            return "sb"
        return "bb" if hb >= vb else "sb"

    if facing and vb > hb + 0.02:
        return "bb"
    if facing and hb > vb + 0.02:
        return "sb"
    if hb < vb:
        return "sb"
    if hb > vb:
        return "bb"
    if not facing:
        return "sb"
    return "bb"


def decide_hu_preflop(snapshot: HandSnapshot) -> Action:
    if snapshot.street != "preflop" or not snapshot.hero_to_act:
        return Action(ActionKind.NONE, "not_hu_preflop_spot")

    if len(snapshot.hero_hole_cards) < 2:
        return Action(ActionKind.NONE, "unknown_hole_cards")

    if not is_heads_up(snapshot):
        return Action(ActionKind.NONE, "not_heads_up")

    role = _infer_blind_role(snapshot)
    if role is None:
        return Action(ActionKind.NONE, "hu_role_unknown")

    key = hole_cards_key(snapshot.hero_hole_cards)
    facing = _facing_bet(snapshot)
    can_check = _can_check(snapshot)
    bb_size = infer_bb_size(snapshot)
    raise_live = voluntary_raise_present(snapshot, bb_size=bb_size)

    if role == "sb" and not raise_live:
        if sb_should_open_raise(snapshot.hero_hole_cards):
            return _open_raise(snapshot, f"hu_sb_open_{key}")
        return Action(ActionKind.FOLD, f"hu_sb_fold_{key}")

    if role == "bb" and can_check and not facing:
        if bb_vs_limp_action(snapshot.hero_hole_cards) == "raise":
            return _open_raise(snapshot, f"hu_bb_iso_{key}")
        return Action(ActionKind.CHECK, f"hu_bb_check_limp_{key}")

    if role == "bb" and facing and raise_live:
        # HU open is always SB — use 8-max BB vs SB chart (same as multiway).
        act = facing_rfi_action("BB", "SB", snapshot.hero_hole_cards)
        if act == "3bet":
            return _three_bet(f"hu_bb_3bet_{key}")
        if act == "call":
            return Action(ActionKind.CALL, f"hu_bb_call_{key}")
        return Action(ActionKind.FOLD, f"hu_bb_fold_{key}")

    if role == "sb" and raise_live and facing:
        act = facing_rfi_action("SB", "BTN", snapshot.hero_hole_cards)
        if act == "3bet":
            return _three_bet(f"hu_sb_3bet_{key}")
        return Action(ActionKind.FOLD, f"hu_sb_fold_vs_raise_{key}")

    return Action(ActionKind.NONE, "hu_preflop_unhandled")


def decide_hu_preflop_or_pair(snapshot: HandSnapshot) -> Action:
    action = decide_hu_preflop(snapshot)
    if action.kind != ActionKind.NONE:
        return action
    return decide_pair_strategy(snapshot)