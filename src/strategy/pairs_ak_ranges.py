"""Hand buckets for pairs_ak (pairs, suited specs, QQ+/AK)."""

from __future__ import annotations

from enum import Enum

from src.poker.hole_cards import hole_cards_key
from src.poker.range_build import (
    all_broadway_combos,
    all_pairs,
    pairs_at_least,
    pairs_between,
    offsuit_connectors_at_least,
    suited_aces,
    suited_connectors_at_least,
    suited_one_gappers_at_least_hand,
    union,
)

SMALL_PAIR_CALL_MULTIPLIER = 12
SUITED_CONNECTOR_CALL_MULTIPLIER = 20
# Postflop draw calls need break-even implied pool × this (1.5 = tighter / fold more).
SPEC_DRAW_ODDS_STRICTNESS = 1.5
# One-card straight draw whose out also completes other two-card straights.
ONE_CARD_SHARED_STRAIGHT_ODDS_MULT = 2.0

SMALL_PAIRS: frozenset[str] = pairs_between("2", "J")
PREMIUM_PAIRS: frozenset[str] = pairs_at_least("Q")
AK_HANDS: frozenset[str] = frozenset({"AKs", "AKo"})
AQO_HANDS: frozenset[str] = frozenset({"AQs", "AQo"})
# 45s and up (canonical 54s … KQs); AKs handled by AK_HANDS.
SUITED_CONNECTORS: frozenset[str] = suited_connectors_at_least("4") - AK_HANDS
SUITED_ACES: frozenset[str] = suited_aces() - AK_HANDS - AQO_HANDS
SPECULATIVE_SUITED: frozenset[str] = union(SUITED_CONNECTORS, SUITED_ACES)

# Cheap call vs short preflop jam (≤4× hero committed): pairs + all Ax s + QJs tier.
SHORT_JAM_PREFLOP_CALL: frozenset[str] = union(
    all_pairs(),
    suited_aces(),
    frozenset({"AKo", "AQo", "KQo", "QJo", "KQs", "QJs"}),
)

SHORT_JAM_MAX_COMMIT_MULTIPLIER = 4

PLAYABLE: frozenset[str] = union(
    SMALL_PAIRS, PREMIUM_PAIRS, AK_HANDS, AQO_HANDS, SPECULATIVE_SUITED
)

# SB complete (~½ bb) in a limped pot, and BTN overlimp of that same range.
# Facing a larger raise, use normal defend / odds.
SB_LIMPED_COMPLETE_CALL: frozenset[str] = union(
    suited_connectors_at_least("4"),
    offsuit_connectors_at_least("4"),
    suited_one_gappers_at_least_hand("6", "4"),
    all_broadway_combos(),
)
# BB defend vs a 2bb min-open stays on the previous complete set.
BB_MIN_OPEN_CALL: frozenset[str] = union(
    suited_connectors_at_least("4"),
    suited_one_gappers_at_least_hand("6", "4"),
    all_broadway_combos(),
)


def sb_limped_complete_call_shape(key: str | None) -> bool:
    return key is not None and key in SB_LIMPED_COMPLETE_CALL


def bb_min_open_call_shape(key: str | None) -> bool:
    return key is not None and key in BB_MIN_OPEN_CALL


class HandBucket(str, Enum):
    OUT = "out"
    SMALL_PAIR = "small_pair"
    SUITED_CONNECTOR = "suited_connector"
    PREMIUM_PAIR = "premium_pair"
    AK = "ak"
    AQO = "aqo"


def classify_hand(cards: list[str]) -> tuple[HandBucket, str | None]:
    key = hole_cards_key(cards)
    if not key:
        return HandBucket.OUT, None
    if key in SMALL_PAIRS:
        return HandBucket.SMALL_PAIR, key
    if key in PREMIUM_PAIRS:
        return HandBucket.PREMIUM_PAIR, key
    if key in AK_HANDS:
        return HandBucket.AK, key
    if key in AQO_HANDS:
        return HandBucket.AQO, key
    if key in SPECULATIVE_SUITED:
        return HandBucket.SUITED_CONNECTOR, key
    return HandBucket.OUT, key