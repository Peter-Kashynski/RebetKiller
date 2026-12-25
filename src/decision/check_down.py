from __future__ import annotations

from src.decision.action import Action, ActionKind
from src.state.hand_state import HandSnapshot


def decide_check_down(snapshot: HandSnapshot) -> Action:
    """
    Passive line: check when free, call when facing a bet (no fold, no raise).
    Only acts when hero_to_act is true.
    """
    if not snapshot.hero_to_act:
        return Action(ActionKind.NONE, "waiting")

    mode = snapshot.check_call_mode
    if mode == "check":
        return Action(ActionKind.CHECK, "check_down")
    if mode == "call":
        return Action(ActionKind.CALL, "check_down_facing_bet")

    labels = {x.upper() for x in snapshot.action_labels}
    if "FOLD" in labels and "BET" in labels and "CALL" not in labels and "CHECK" not in labels:
        return Action(ActionKind.CHECK, "check_down_heuristic")
    if "FOLD" in labels:
        return Action(ActionKind.CALL, "call_down_heuristic")

    return Action(ActionKind.CHECK, "check_down_default_middle_button")