





"""
Simplified global open (RFI) range — same from every seat.

All pairs; suited connectors 54s+ (45-and-up); suited one-gappers QTs+; QJo+ offsuit.
Does not replace chart ranges in preflop_8max_ranges.py.
"""

from __future__ import annotations

from src.poker.hole_cards import hole_cards_key
from src.poker.range_build import (
    all_pairs,
    offsuit_high_low,
    pairs_at_least,
    pairs_between,
    suited_aces,
    suited_connectors_at_least,
    suited_one_gappers_at_least_hand,
    union,
)

# Facing open ≤4bb: full open range to call; 5–10bb: tighter calls; >10bb: premium only.
SIMPLE_LARGE_OPEN_MIN_BB = 5.0
SIMPLE_HUGE_OPEN_MIN_BB = 10.0

# 45s and up: suited connectors only (54s … AKs).
_CONNECTORS_45_UP = suited_connectors_at_least("4")

# Suited one-gappers QTs and stronger (QTs, KTs, AQs, …).
_ONE_GAPPERS_QT_PLUS = suited_one_gappers_at_least_hand("Q", "T")

# QJo and better offsuit broadways.
_OFFSUIT_QJO_PLUS = union(
    offsuit_high_low("Q", "J"),
    frozenset({"KQo", "KJo", "AJo", "AQo", "AKo"}),
)

SIMPLE_OPEN_RAISE: frozenset[str] = union(
    all_pairs(),
    suited_aces(),
    _CONNECTORS_45_UP,
    _ONE_GAPPERS_QT_PLUS,
    _OFFSUIT_QJO_PLUS,
)


SIMPLE_THREE_BET: frozenset[str] = union(
    pairs_at_least("Q"),
    frozenset({"AKs"}),
)

# Facing an open of 5–10bb (after 3-bet hands): pairs below QQ and AKo only.
SIMPLE_CALL_VS_LARGE_OPEN: frozenset[str] = union(
    pairs_between("2", "J"),
    frozenset({"AKo"}),
)

# Facing an open over 10bb: call only; jam KK+ separately.
SIMPLE_CALL_VS_HUGE_OPEN: frozenset[str] = frozenset({"QQ", "AKo", "AKs"})

SIMPLE_JAM_VS_HUGE_OPEN: frozenset[str] = union(
    pairs_at_least("K"),
)


def should_simple_open(cards: list[str]) -> bool:
    key = hole_cards_key(cards)
    return key is not None and key in SIMPLE_OPEN_RAISE


def simple_facing_open_action(
    cards: list[str],
    *,
    open_to_bb: float | None = None,
) -> str:
    """
    vs open ≤4bb: 3-bet QQ+/AKs; call rest of SIMPLE_OPEN_RAISE.

    vs 5–10bb (size unknown → treat as 5–10bb): 3-bet QQ+/AKs;
    call 22–JJ and AKo.

    vs >10bb: jam KK+/AA at 100%; call QQ, AKo, AKs; fold rest.
    """
    key = hole_cards_key(cards)
    if not key:
        return "fold"
    if (
        open_to_bb is not None
        and open_to_bb > SIMPLE_HUGE_OPEN_MIN_BB + 0.05
    ):
        if key in SIMPLE_JAM_VS_HUGE_OPEN:
            return "jam"
        if key in SIMPLE_CALL_VS_HUGE_OPEN:
            return "call"
        return "fold"
    if key in SIMPLE_THREE_BET:
        return "3bet"
    unknown_size = open_to_bb is None
    large = unknown_size or open_to_bb >= SIMPLE_LARGE_OPEN_MIN_BB - 0.05
    if large:
        if key in SIMPLE_CALL_VS_LARGE_OPEN:
            return "call"
        return "fold"
    if key in SIMPLE_OPEN_RAISE:
        return "call"
    return "fold"