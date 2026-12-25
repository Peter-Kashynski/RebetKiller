"""8-max preflop from PokerCoaching charts (9-max PDF, UTG shifted)."""

from __future__ import annotations

import json
from pathlib import Path

from src.config import ROOT
from src.decision.action import Action, ActionKind
from src.decision.check_down import decide_check_down
from src.decision.hu_preflop import decide_hu_preflop, is_heads_up
from src.decision.pair_strategy import (
    _can_check,
    _facing_bet,
    decide_pair_strategy,
)
from src.poker.hole_cards import hole_cards_key
from src.poker.position_8max import (
    OPENER_TO_CHART_BUCKET,
    TableLayout8,
    hero_position_8max_with_fallback,
    infer_bb_size,
    infer_button_from_blinds,
    likely_raiser_anchor,
    villain_limped_to_bb,
    voluntary_raise_present,
)
from src.strategy.preflop_8max_ranges import facing_rfi_action, should_rfi
from src.strategy.sizing import THREE_BET_POT_PERCENT, preflop_open_to_bb
from src.state.hand_state import HandSnapshot

_TABLE_CFG_PATH = ROOT / "config" / "strategy" / "8max_table.json"


def is_preflop_spot(snapshot: HandSnapshot) -> bool:
    """DOM sometimes flips street early; phantom board slots are still preflop."""
    if snapshot.board_card_count == 0 or snapshot.street == "preflop":
        return True
    if len(snapshot.board_cards) == 0:
        return snapshot.confidence.get("board_cards_dom", 0.0) < 0.5
    return False


def _load_table_layout(snapshot: HandSnapshot) -> TableLayout8 | None:
    btn: int | None = None
    if _TABLE_CFG_PATH.is_file():
        data = json.loads(_TABLE_CFG_PATH.read_text(encoding="utf-8"))
        raw = data.get("button_anchor")
        if raw is not None:
            btn = int(raw)
        clockwise = data.get("seat_anchors_clockwise")
        if btn is not None and clockwise:
            return TableLayout8(button_anchor=btn, seat_anchors_clockwise=tuple(int(x) for x in clockwise))
    inferred = infer_button_from_blinds(snapshot)
    if inferred is not None:
        return TableLayout8(button_anchor=inferred)
    return None


def _open_raise(snapshot: HandSnapshot, reason: str) -> Action:
    bb_size = infer_bb_size(snapshot)
    return Action(
        ActionKind.RAISE,
        reason,
        raise_to_bb=preflop_open_to_bb(snapshot, bb_size=bb_size),
    )


def _three_bet(reason: str) -> Action:
    return Action(ActionKind.RAISE, reason, raise_pot_percent=THREE_BET_POT_PERCENT)


def decide_chart_8max_preflop(snapshot: HandSnapshot) -> Action:
    if not is_preflop_spot(snapshot) or not snapshot.hero_to_act:
        return Action(ActionKind.NONE, "not_preflop_spot")
    if len(snapshot.hero_hole_cards) < 2:
        return Action(ActionKind.NONE, "unknown_hole_cards")

    if is_heads_up(snapshot):
        return decide_hu_preflop(snapshot)

    layout = _load_table_layout(snapshot)
    hero_pos = hero_position_8max_with_fallback(snapshot, layout)
    if hero_pos is None:
        return Action(ActionKind.NONE, "position_unknown")

    key = hole_cards_key(snapshot.hero_hole_cards)
    bb_size = infer_bb_size(snapshot)
    facing = _facing_bet(snapshot)
    raise_live = voluntary_raise_present(snapshot, bb_size=bb_size)
    can_check = _can_check(snapshot)

    # BB vs SB (or single) limp — use BB vs SB PDF defend chart as iso (raise/call/check).
    if hero_pos == "BB" and not raise_live and villain_limped_to_bb(snapshot, bb_size=bb_size):
        act = facing_rfi_action("BB", "SB", snapshot.hero_hole_cards)
        if act == "3bet":
            return _three_bet(f"chart_bb_iso_sb_{key}")
        if act == "call":
            if can_check:
                return Action(ActionKind.CHECK, f"chart_bb_check_limp_{key}")
            if facing:
                return Action(ActionKind.CALL, f"chart_bb_call_limp_{key}")
        if can_check:
            return Action(ActionKind.CHECK, f"chart_bb_check_limp_{key}")
        if facing:
            return Action(ActionKind.FOLD, f"chart_bb_fold_limp_{key}")
        return Action(ActionKind.FOLD, f"chart_bb_fold_limp_{key}")
    elif hero_pos == "BB" and can_check and not raise_live:
        return Action(ActionKind.CHECK, f"chart_bb_check_{key}")

    # CALL UI with only SB/BB out = unopened pot (e.g. BTN completing to BB).
    if not raise_live:
        if should_rfi(hero_pos, snapshot.hero_hole_cards):
            return _open_raise(snapshot, f"chart_rfi_{hero_pos}_{key}")
        if hero_pos == "SB":
            return Action(ActionKind.FOLD, f"chart_sb_fold_{key}")
        if can_check:
            return Action(ActionKind.CHECK, f"chart_check_{hero_pos}_{key}")
        if facing:
            return Action(ActionKind.FOLD, f"chart_fold_bb_only_{hero_pos}_{key}")
        return Action(ActionKind.FOLD, f"chart_fold_{hero_pos}_{key}")

    raiser_anchor = likely_raiser_anchor(snapshot, bb_size=bb_size)
    opener_pos = None
    if layout is not None and raiser_anchor is not None:
        opener_pos = layout.position_for_anchor(raiser_anchor)
    # Default EP bucket if raiser seat unknown.
    opener_bucket = (
        OPENER_TO_CHART_BUCKET.get(opener_pos) if opener_pos else "UTG_UTG1"
    )
    if opener_pos is None and hero_pos == "BB" and raise_live:
        opener_bucket = "SB"

    act = facing_rfi_action(hero_pos, opener_bucket, snapshot.hero_hole_cards)
    if act == "3bet":
        return _three_bet(f"chart_3bet_{hero_pos}_vs_{opener_bucket}_{key}")
    if act == "call":
        return Action(ActionKind.CALL, f"chart_call_{hero_pos}_vs_{opener_bucket}_{key}")
    return Action(ActionKind.FOLD, f"chart_fold_{hero_pos}_vs_{opener_bucket}_{key}")


def _chart_preflop_none_fallback(snapshot: HandSnapshot, chart_none: Action) -> Action:
    """After chart returned NONE on hero's preflop turn — wait or fold, never limp."""
    if not is_preflop_spot(snapshot) or not snapshot.hero_to_act:
        return chart_none
    if len(snapshot.hero_hole_cards) < 2:
        return Action(ActionKind.NONE, "unknown_hole_cards")
    if chart_none.reason in ("not_preflop_spot", "not_heads_up", "not_hu_preflop_spot"):
        return chart_none
    return Action(ActionKind.FOLD, "chart_preflop_spot_unhandled")


def decide_chart_preflop_or_pair(snapshot: HandSnapshot) -> Action:
    action = decide_chart_8max_preflop(snapshot)
    if action.kind != ActionKind.NONE:
        return action
    if is_preflop_spot(snapshot) and snapshot.hero_to_act:
        return _chart_preflop_none_fallback(snapshot, action)
    return decide_pair_strategy(snapshot)


def decide_chart_preflop_check_down(snapshot: HandSnapshot) -> Action:
    """Chart/GTO preflop only; postflop passively check/call (no pair bot)."""
    action = decide_chart_8max_preflop(snapshot)
    if action.kind != ActionKind.NONE:
        return action
    if is_preflop_spot(snapshot) and snapshot.hero_to_act:
        return _chart_preflop_none_fallback(snapshot, action)
    return decide_check_down(snapshot)