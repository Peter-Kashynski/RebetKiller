"""Simplified same-range-every-seat preflop; check-down postflop."""

from __future__ import annotations

from src.decision.action import Action, ActionKind
from src.decision.chart_preflop import (
    _load_table_layout,
    _open_raise,
    is_preflop_spot,
)
from src.decision.hu_preflop import is_heads_up
from src.decision.pair_strategy import _can_check, _facing_bet
from src.poker.hole_cards import hole_cards_key
from src.poker.position_8max import (
    facing_3bet_after_hero_open,
    hero_opened_preflop,
    hero_position_8max_with_fallback,
    infer_bb_size,
    open_has_caller,
    preflop_facing_4bet_plus,
    preflop_open_bet_size,
    villain_limped_to_bb,
    voluntary_raise_present,
)
from src.state.hand_state import HandSnapshot
from src.strategy.simple_preflop_ranges import (
    SIMPLE_OPEN_RAISE,
    SIMPLE_THREE_BET,
    should_simple_open,
    simple_facing_open_action,
)
from src.strategy.sizing import (
    SIMPLE_FOUR_BET_PLUS_POT_PERCENT,
    SIMPLE_THREE_BET_POT_OVER_CALL,
    SIMPLE_THREE_BET_POT_PERCENT,
)


def _simple_three_bet(snapshot: HandSnapshot, *, bb_size: float, reason: str) -> Action:
    pct = (
        SIMPLE_THREE_BET_POT_OVER_CALL
        if open_has_caller(snapshot, bb_size=bb_size)
        else SIMPLE_THREE_BET_POT_PERCENT
    )
    return Action(ActionKind.RAISE, reason, raise_pot_percent=pct)


def _facing_4bet_plus(
    snapshot: HandSnapshot,
    *,
    label: str,
    key: str | None,
) -> Action:
    if key is not None and key in SIMPLE_THREE_BET:
        return Action(
            ActionKind.RAISE,
            f"simple_jam_vs_4bet_{label}_{key}",
            raise_pot_percent=SIMPLE_FOUR_BET_PLUS_POT_PERCENT,
        )
    return Action(ActionKind.FOLD, f"simple_fold_vs_4bet_{label}_{key or 'xx'}")


def _cheap_call_vs_3bet_after_our_open(snapshot: HandSnapshot) -> bool:
    to_call = snapshot.to_call
    if to_call is None:
        return False
    hero_seat = next((s for s in snapshot.seats.values() if s.is_hero), None)
    if hero_seat is None:
        return False
    our_post = hero_seat.street_bet or 0.0
    return to_call <= our_post + 0.03


def _facing_cheap_3bet_after_our_open(
    snapshot: HandSnapshot,
    *,
    label: str,
    key: str | None,
) -> Action:
    if key is not None and key in SIMPLE_THREE_BET:
        return Action(
            ActionKind.RAISE,
            f"simple_4bet_vs_3bet_{label}_{key}",
            raise_pot_percent=SIMPLE_FOUR_BET_PLUS_POT_PERCENT,
        )
    if key is not None and key in SIMPLE_OPEN_RAISE:
        return Action(ActionKind.CALL, f"simple_call_vs_3bet_{label}_{key}")
    return Action(ActionKind.FOLD, f"simple_fold_vs_3bet_{label}_{key or 'xx'}")


def _facing_open(
    snapshot: HandSnapshot,
    *,
    bb_size: float,
    label: str,
    key: str | None,
) -> Action:
    if preflop_facing_4bet_plus(snapshot, bb_size=bb_size):
        return _facing_4bet_plus(snapshot, label=label, key=key)
    if (
        facing_3bet_after_hero_open(snapshot, bb_size=bb_size)
        and _cheap_call_vs_3bet_after_our_open(snapshot)
    ):
        return _facing_cheap_3bet_after_our_open(snapshot, label=label, key=key)
    if key is None:
        return Action(ActionKind.FOLD, f"simple_fold_vs_open_{label}")
    open_sz = preflop_open_bet_size(snapshot, bb_size=bb_size)
    open_to_bb = (open_sz / bb_size) if open_sz is not None and bb_size > 0 else None
    act = simple_facing_open_action(
        snapshot.hero_hole_cards,
        open_to_bb=open_to_bb,
    )
    if act == "jam":
        return Action(
            ActionKind.RAISE,
            f"simple_jam_vs_huge_open_{label}_{key}",
            raise_pot_percent=SIMPLE_FOUR_BET_PLUS_POT_PERCENT,
        )
    if act == "3bet":
        return _simple_three_bet(
            snapshot,
            bb_size=bb_size,
            reason=f"simple_3bet_vs_open_{label}_{key}",
        )
    if act == "call":
        return Action(ActionKind.CALL, f"simple_call_vs_open_{label}_{key}")
    return Action(ActionKind.FOLD, f"simple_fold_vs_open_{label}_{key}")


def decide_hu_simple_preflop(snapshot: HandSnapshot) -> Action:
    from src.decision.hu_preflop import _infer_blind_role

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
        if should_simple_open(snapshot.hero_hole_cards):
            return _open_raise(snapshot, f"simple_sb_open_{key}")
        return Action(ActionKind.FOLD, f"simple_sb_fold_{key}")

    if role == "bb" and can_check and not facing and not raise_live:
        if villain_limped_to_bb(snapshot, bb_size=bb_size) and should_simple_open(
            snapshot.hero_hole_cards
        ):
            return _open_raise(snapshot, f"simple_bb_iso_{key}")
        return Action(ActionKind.CHECK, f"simple_bb_check_{key}")

    if facing and raise_live:
        return _facing_open(snapshot, bb_size=bb_size, label="HU", key=key)

    if hero_opened_preflop(snapshot, bb_size=bb_size) and _facing_bet(snapshot):
        return _facing_open(snapshot, bb_size=bb_size, label="HU", key=key)

    if role == "sb" and facing and not raise_live:
        if should_simple_open(snapshot.hero_hole_cards):
            return _open_raise(snapshot, f"simple_sb_open_{key}")
        return Action(ActionKind.FOLD, f"simple_sb_fold_{key}")

    return Action(ActionKind.NONE, "simple_hu_unhandled")


def decide_simple_8max_preflop(snapshot: HandSnapshot) -> Action:
    if not is_preflop_spot(snapshot) or not snapshot.hero_to_act:
        return Action(ActionKind.NONE, "not_preflop_spot")
    if len(snapshot.hero_hole_cards) < 2:
        return Action(ActionKind.NONE, "unknown_hole_cards")

    if is_heads_up(snapshot):
        return decide_hu_simple_preflop(snapshot)

    layout = _load_table_layout(snapshot)
    hero_pos = hero_position_8max_with_fallback(snapshot, layout)
    if hero_pos is None:
        return Action(ActionKind.NONE, "position_unknown")

    key = hole_cards_key(snapshot.hero_hole_cards)
    bb_size = infer_bb_size(snapshot)
    facing = _facing_bet(snapshot)
    raise_live = voluntary_raise_present(snapshot, bb_size=bb_size)
    can_check = _can_check(snapshot)

    if hero_pos == "BB" and not raise_live and villain_limped_to_bb(snapshot, bb_size=bb_size):
        if should_simple_open(snapshot.hero_hole_cards):
            return _open_raise(snapshot, f"simple_bb_iso_{key}")
        if can_check:
            return Action(ActionKind.CHECK, f"simple_bb_check_limp_{key}")
        return Action(ActionKind.FOLD, f"simple_bb_fold_limp_{key}")
    if hero_pos == "BB" and can_check and not raise_live:
        return Action(ActionKind.CHECK, f"simple_bb_check_{key}")

    if not raise_live:
        if should_simple_open(snapshot.hero_hole_cards):
            return _open_raise(snapshot, f"simple_rfi_{hero_pos}_{key}")
        if hero_pos == "SB":
            return Action(ActionKind.FOLD, f"simple_sb_fold_{key}")
        if can_check:
            return Action(ActionKind.CHECK, f"simple_check_{hero_pos}_{key}")
        if facing:
            return Action(ActionKind.FOLD, f"simple_fold_unopened_{hero_pos}_{key}")
        return Action(ActionKind.FOLD, f"simple_fold_{hero_pos}_{key}")

    if raise_live and facing:
        return _facing_open(snapshot, bb_size=bb_size, label=hero_pos, key=key)

    return Action(ActionKind.FOLD, f"simple_fold_vs_open_{hero_pos}_{key}")


def decide_simple_preflop_only(snapshot: HandSnapshot) -> Action:
    """Simple preflop chart only — no postflop clicks (you play flop+ manually)."""
    action = decide_simple_8max_preflop(snapshot)
    if action.kind != ActionKind.NONE:
        return action
    if is_preflop_spot(snapshot) and snapshot.hero_to_act:
        if len(snapshot.hero_hole_cards) < 2:
            return Action(ActionKind.NONE, "unknown_hole_cards")
        return Action(ActionKind.FOLD, "simple_preflop_unhandled")
    return Action(ActionKind.NONE, "simple_preflop_postflop_skip")