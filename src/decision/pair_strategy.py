from __future__ import annotations

from src.decision.action import Action, ActionKind
from src.poker.hand_strength import has_at_least_pair
from src.state.hand_state import HandSnapshot


def _facing_bet(snapshot: HandSnapshot) -> bool:
    if snapshot.check_call_mode == "call":
        return True
    if snapshot.check_call_mode == "check":
        return False
    labels = {x.upper() for x in snapshot.action_labels}
    return "CALL" in labels and "CHECK" not in labels


def _can_check(snapshot: HandSnapshot) -> bool:
    if snapshot.check_call_mode == "check":
        return True
    labels = {x.upper() for x in snapshot.action_labels}
    return "CHECK" in labels


def _can_raise(snapshot: HandSnapshot) -> bool:
    labels = {x.upper() for x in snapshot.action_labels}
    return "RAISE" in labels


def _can_bet(snapshot: HandSnapshot) -> bool:
    labels = {x.upper() for x in snapshot.action_labels}
    return "BET" in labels


def decide_pair_strategy(snapshot: HandSnapshot) -> Action:
    if not snapshot.hero_to_act:
        return Action(ActionKind.NONE, "waiting")

    if len(snapshot.hero_hole_cards) < 2:
        return Action(ActionKind.NONE, "unknown_hole_cards")

    # Temporary: never fold preflop; call any bet, check when free (no open raises).
    if snapshot.street == "preflop":
        facing = _facing_bet(snapshot)
        if facing:
            return Action(ActionKind.CALL, "preflop_call_any")
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, "preflop_check")
        return Action(ActionKind.CALL, "preflop_call_heuristic")

    paired = has_at_least_pair(
        hero_hole_cards=snapshot.hero_hole_cards,
        board_cards=snapshot.board_cards,
    )
    facing = _facing_bet(snapshot)

    if paired:
        if facing:
            return Action(ActionKind.CALL, "pair_or_better_call")
        if _can_check(snapshot):
            # DOM often shows only FOLD+CHECK until presets are parsed; still try 50%+BET.
            return Action(ActionKind.BET_HALF_POT, "pair_or_better_bet_half_pot")
        return Action(ActionKind.CALL, "pair_call_heuristic")

    if facing:
        return Action(ActionKind.FOLD, "below_pair_fold")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, "below_pair_check")
    return Action(ActionKind.FOLD, "below_pair_fold_heuristic")