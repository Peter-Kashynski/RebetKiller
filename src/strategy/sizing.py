"""Bet/raise sizing knobs (approximation — DOM preset labels)."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.state.hand_state import HandSnapshot

OPEN_RAISE_BB = 3.0
OPEN_RAISE_BB_OVER_LIMPERS = 4.0
THREE_BET_POT_PERCENT = 75
SIMPLE_THREE_BET_POT_PERCENT = 75
SIMPLE_THREE_BET_POT_OVER_CALL = 100
SIMPLE_FOUR_BET_PLUS_POT_PERCENT = 100


def preflop_open_to_bb(snapshot: HandSnapshot, *, bb_size: float) -> float:
    """3bb first-in; 4bb when one or more players have limped to the BB."""
    from src.poker.position_8max import count_limpers

    if count_limpers(snapshot, bb_size=bb_size) >= 1:
        return OPEN_RAISE_BB_OVER_LIMPERS
    return OPEN_RAISE_BB