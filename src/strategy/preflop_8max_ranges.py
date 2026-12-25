"""
PokerCoaching preflop charts (9-max PDF) adapted for 8-max: no true UTG.

8-max UTG  -> PDF UTG+1 RFI / EP opener bucket UTG/UTG+1
8-max UTG+1 -> PDF UTG+2 / bucket UTG+2
LJ–BTN, blinds align with PDF labels.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.poker.hole_cards import hole_cards_key
from src.poker.position_8max import OpenerChartBucket, Position8
from src.poker.range_build import (
    ace_blockers_suited,
    all_pairs,
    offsuit_high_low,
    pairs_at_least,
    pairs_between,
    suited_aces,
    suited_connectors_down_to,
    suited_high_low,
    union,
)

# --- RFI (raise first in; SB uses raise-or-fold subset from chart — no limp) ---

_RFI_UTG = union(
    pairs_at_least("5"),
    suited_aces(),
    suited_high_low("K", "9"),
    suited_high_low("Q", "9"),
    suited_high_low("J", "9"),
    frozenset({"T9s", "98s", "87s", "76s"}),
    offsuit_high_low("A", "J"),
    frozenset({"AKo", "AQo", "AJo", "KQo"}),
)

_RFI_UTG1 = union(
    pairs_at_least("4"),
    suited_aces(),
    suited_high_low("K", "8"),
    suited_high_low("Q", "9"),
    suited_high_low("J", "9"),
    suited_high_low("T", "8"),
    frozenset({"98s", "87s", "76s", "65s"}),
    offsuit_high_low("A", "J"),
    frozenset({"KQo"}),
)

_RFI_LJ = union(
    all_pairs(),
    suited_aces(),
    suited_high_low("K", "6"),
    suited_high_low("Q", "8"),
    suited_high_low("J", "8"),
    suited_high_low("T", "8"),
    suited_high_low("9", "7"),
    frozenset({"87s", "76s", "65s", "54s"}),
    offsuit_high_low("A", "T"),
    offsuit_high_low("K", "J"),
)

_RFI_HJ = union(
    all_pairs(),
    suited_high_low("A", "2", high_is_ace=True),
    suited_high_low("K", "2"),
    suited_high_low("Q", "5"),
    suited_high_low("J", "7"),
    suited_high_low("T", "7"),
    suited_high_low("9", "7"),
    suited_high_low("8", "6"),
    frozenset({"76s", "65s", "54s"}),
    offsuit_high_low("A", "T"),
    offsuit_high_low("K", "J"),
)

_RFI_CO = union(
    all_pairs(),
    suited_aces(),
    suited_high_low("K", "2"),
    suited_high_low("Q", "2"),
    suited_high_low("J", "5"),
    suited_high_low("T", "6"),
    suited_high_low("9", "6"),
    suited_high_low("8", "5"),
    suited_high_low("7", "5"),
    suited_high_low("6", "4"),
    frozenset({"54s"}),
    offsuit_high_low("A", "9"),
    offsuit_high_low("K", "T"),
    offsuit_high_low("Q", "T"),
    frozenset({"JTo"}),
)

_RFI_BTN = union(
    all_pairs(),
    suited_high_low("A", "2", high_is_ace=True),
    suited_high_low("K", "2"),
    suited_high_low("Q", "2"),
    suited_high_low("J", "2"),
    suited_high_low("T", "2"),
    suited_high_low("9", "5"),
    suited_high_low("8", "4"),
    suited_high_low("7", "4"),
    suited_high_low("6", "3"),
    suited_high_low("5", "3"),
    frozenset({"43s"}),
    offsuit_high_low("A", "2"),
    offsuit_high_low("K", "5"),
    offsuit_high_low("Q", "8"),
    offsuit_high_low("J", "8"),
    offsuit_high_low("T", "8"),
    frozenset({"98o"}),
)

# SB: same open as BTN for now (raise-or-fold; no limp automation).
_RFI_SB = _RFI_BTN

RFI_RAISE: dict[Position8, frozenset[str]] = {
    "UTG": _RFI_UTG,
    "UTG1": _RFI_UTG1,
    "LJ": _RFI_LJ,
    "HJ": _RFI_HJ,
    "CO": _RFI_CO,
    "BTN": _RFI_BTN,
    "SB": _RFI_SB,
}


@dataclass(frozen=True)
class DefendRange:
    three_bet: frozenset[str]
    call: frozenset[str]

    def action(self, key: str) -> str:
        if key in self.three_bet:
            return "3bet"
        if key in self.call:
            return "call"
        return "fold"


# --- Facing RFI: EP/MP (PDF page 4) ---

_EP_VALUE_3B = frozenset({"AA", "KK", "QQ", "AKs", "AKo"})


def _ep_vs_utg_bucket() -> DefendRange:
    """UTG+1 vs UTG / UTG+2 vs UTG|UTG+1 (8-max UTG1 vs UTG bucket)."""
    return DefendRange(
        three_bet=_EP_VALUE_3B,
        call=union(pairs_between("T", "J"), frozenset({"AQs", "AJs", "KQs"})),
    )


def _lj_vs_utg_bucket() -> DefendRange:
    """LJ vs UTG/UTG+1; HJ vs UTG."""
    return DefendRange(
        three_bet=union(
            _EP_VALUE_3B,
            ace_blockers_suited(),
            frozenset({"KJs", "ATs"}),
        ),
        call=union(
            pairs_between("9", "J"),
            frozenset({"AQs", "AJs", "KQs", "QJs", "JTs"}),
        ),
    )


def _lj_vs_utg2() -> DefendRange:
    """LJ vs UTG+2."""
    return DefendRange(
        three_bet=union(
            _EP_VALUE_3B,
            ace_blockers_suited(),
            frozenset({"KJs", "KTs", "QJs", "ATs"}),
        ),
        call=union(
            pairs_between("8", "J"),
            frozenset({"AQs", "AJs", "KQs", "JTs"}),
        ),
    )


def _hj_vs_utg_bucket() -> DefendRange:
    """HJ vs UTG+1."""
    return DefendRange(
        three_bet=union(
            _EP_VALUE_3B,
            ace_blockers_suited(),
            frozenset({"KJs", "ATs"}),
        ),
        call=union(
            pairs_between("8", "J"),
            frozenset({"AQs", "AJs", "KQs", "QJs", "JTs", "T9s"}),
        ),
    )


def _hj_vs_utg2() -> DefendRange:
    """HJ vs UTG+2."""
    return DefendRange(
        three_bet=union(
            _EP_VALUE_3B,
            ace_blockers_suited(),
            frozenset({"KJs", "KTs", "QJs", "ATs"}),
        ),
        call=union(
            pairs_between("7", "J"),
            frozenset({"AQs", "AJs", "KQs", "JTs", "T9s", "98s"}),
        ),
    )


def _hj_vs_lj() -> DefendRange:
    """HJ vs LJ."""
    return DefendRange(
        three_bet=union(
            pairs_at_least("J"),
            frozenset({"AKs", "AQs", "AKo", "AQo"}),
            ace_blockers_suited(),
            suited_high_low("K", "T"),
            suited_high_low("Q", "T"),
            frozenset({"JTs", "T9s", "ATs"}),
        ),
        call=union(
            pairs_between("6", "T"),
            frozenset({"AJs", "KQs", "98s", "87s", "76s"}),
        ),
    )


# --- Facing RFI: CO (PDF page 5) ---


def _co_vs_utg_bucket() -> DefendRange:
    return DefendRange(
        three_bet=union(
            _EP_VALUE_3B,
            ace_blockers_suited(),
            frozenset({"KJs", "KTs", "QJs"}),
        ),
        call=union(
            pairs_between("6", "J"),
            frozenset({"AQs", "AJs", "KQs"}),
        ),
    )


def _co_vs_utg2() -> DefendRange:
    return DefendRange(
        three_bet=union(
            _EP_VALUE_3B,
            ace_blockers_suited(),
            frozenset({"KJs", "KTs", "QJs", "JTs", "87s"}),
        ),
        call=union(
            pairs_between("6", "J"),
            frozenset({"AQs", "AJs", "KQs", "QTs", "J9s", "T9s", "98s"}),
        ),
    )


def _co_vs_lj() -> DefendRange:
    return DefendRange(
        three_bet=union(
            pairs_at_least("J"),
            frozenset({"AKs", "AQs", "AKo"}),
            ace_blockers_suited(),
            suited_high_low("K", "T"),
            suited_high_low("Q", "T"),
            frozenset({"JTs", "T9s", "87s"}),
        ),
        call=union(
            all_pairs(),
            suited_high_low("A", "T"),
            frozenset({"KJs", "J9s", "98s", "87s", "76s", "65s", "54s"}),
        ),
    )


def _co_vs_hj() -> DefendRange:
    return DefendRange(
        three_bet=union(
            pairs_at_least("J"),
            frozenset({"AKs", "AQs", "AKo", "AQo"}),
            ace_blockers_suited(),
            suited_high_low("K", "T"),
            suited_high_low("Q", "T"),
            suited_high_low("J", "9"),
            suited_high_low("T", "8"),
            frozenset({"98s", "87s", "76s"}),
        ),
        call=union(
            all_pairs(),
            suited_high_low("A", "T"),
            frozenset({"KJs", "K9s", "Q9s", "J8s", "97s", "86s", "75s", "65s"}),
        ),
    )


# --- Facing RFI: BTN (PDF page 6) ---


def _btn_vs_utg_bucket() -> DefendRange:
    return DefendRange(
        three_bet=union(
            frozenset({"AA", "KK", "QQ", "AKs"}),
            ace_blockers_suited(),
            frozenset({"AQs", "AKo", "AJo", "ATo"}),
        ),
        call=union(
            all_pairs(),
            frozenset({"KQs", "KJs", "KTs", "QJs", "QTs", "JTs", "T9s", "98s", "87s", "76s", "65s", "54s", "AQo"}),
        ),
    )


def _btn_vs_utg2() -> DefendRange:
    return DefendRange(
        three_bet=union(
            pairs_at_least("J"),
            frozenset({"AKs", "AKo"}),
            suited_high_low("A", "9"),
            ace_blockers_suited(),
            offsuit_high_low("A", "T"),
        ),
        call=union(
            all_pairs(),
            suited_high_low("K", "T"),
            suited_high_low("Q", "T"),
            frozenset({"JTs", "T9s", "98s", "87s", "76s", "65s", "54s", "43s", "AQo"}),
        ),
    )


def _btn_vs_lj() -> DefendRange:
    return DefendRange(
        three_bet=union(
            pairs_at_least("J"),
            frozenset({"AKs", "AKo"}),
            suited_high_low("A", "8"),
            ace_blockers_suited(),
            offsuit_high_low("A", "T"),
            frozenset({"KQs"}),
        ),
        call=union(
            all_pairs(),
            suited_high_low("K", "9"),
            suited_high_low("Q", "9"),
            suited_high_low("J", "9"),
            frozenset({"T9s", "98s", "87s", "76s", "65s", "54s", "43s", "AQo"}),
        ),
    )


def _btn_vs_hj() -> DefendRange:
    return DefendRange(
        three_bet=union(
            pairs_at_least("T"),
            frozenset({"AKs", "AQs", "AKo"}),
            suited_high_low("A", "2", high_is_ace=True),
            offsuit_high_low("A", "J"),
            frozenset({"KQs", "KJs", "KQo"}),
        ),
        call=union(
            all_pairs(),
            suited_high_low("K", "9"),
            suited_high_low("Q", "9"),
            suited_high_low("J", "9"),
            suited_high_low("T", "8"),
            frozenset({"98s", "97s", "87s", "76s", "65s", "54s", "43s", "32s", "AQo", "ATo"}),
        ),
    )


def _btn_vs_co() -> DefendRange:
    return DefendRange(
        three_bet=union(
            pairs_at_least("T"),
            frozenset({"AKs", "AJs", "AQs", "AKo", "AQo"}),
            suited_high_low("A", "2", high_is_ace=True),
            offsuit_high_low("A", "9"),
            suited_high_low("K", "T"),
            frozenset({"KQo", "QJs", "JTs"}),
        ),
        call=union(
            all_pairs(),
            suited_high_low("K", "6"),
            suited_high_low("Q", "8"),
            suited_high_low("J", "8"),
            suited_high_low("T", "7"),
            frozenset({"98s", "97s", "87s", "86s", "76s", "75s", "65s", "64s", "54s", "43s", "32s", "ATo", "KJo", "KTo", "QJo"}),
        ),
    )


# BB vs opener (PDF Big Blind section; UTG bucket = 8-max UTG open).
_BB_VS_UTG_UTG1 = DefendRange(
    three_bet=union(
        pairs_at_least("J"),
        frozenset({"AKs", "AKo"}),
        suited_high_low("A", "2", high_is_ace=True),
        suited_high_low("K", "9"),
        suited_high_low("Q", "9"),
        suited_high_low("J", "9"),
        frozenset({"T9s", "98s", "87s"}),
    ),
    call=union(
        pairs_at_least("2"),
        suited_high_low("A", "6"),
        suited_high_low("K", "T"),
        suited_high_low("Q", "T"),
        frozenset({"JTs"}),
        offsuit_high_low("A", "J"),
        frozenset({"KQo"}),
        suited_connectors_down_to("4"),
    ),
)

_BB_VS_UTG2 = DefendRange(
    three_bet=union(
        pairs_at_least("T"),
        frozenset({"AQs", "AKo"}),
        suited_high_low("A", "2", high_is_ace=True),
        suited_high_low("K", "9"),
        suited_high_low("Q", "9"),
        suited_high_low("J", "9"),
        suited_connectors_down_to("5"),
    ),
    call=union(
        pairs_at_least("2"),
        suited_high_low("A", "6"),
        suited_high_low("A", "J"),
        suited_high_low("K", "T"),
        suited_high_low("Q", "T"),
        frozenset({"JTs"}),
        offsuit_high_low("A", "T"),
        offsuit_high_low("K", "J"),
    ),
)

_BB_VS_LJ = DefendRange(
    three_bet=union(
        pairs_at_least("9"),
        frozenset({"AJs", "AQs", "AKs", "AKo"}),
        suited_high_low("A", "2", high_is_ace=True),
        suited_high_low("K", "9"),
        suited_high_low("Q", "9"),
        frozenset({"76s", "65s", "54s"}),
    ),
    call=union(
        pairs_at_least("2"),
        suited_high_low("A", "5"),
        suited_high_low("K", "8"),
        suited_high_low("Q", "9"),
        suited_high_low("J", "9"),
        frozenset({"T9s", "98s"}),
        offsuit_high_low("A", "T"),
        offsuit_high_low("K", "J"),
        frozenset({"QJo"}),
    ),
)

_BB_VS_HJ = DefendRange(
    three_bet=union(
        pairs_at_least("8"),
        frozenset({"ATs", "AJs", "AQs", "AKs", "AQo"}),
        suited_high_low("A", "2", high_is_ace=True),
        suited_high_low("K", "5"),
        suited_high_low("Q", "5"),
    ),
    call=union(
        pairs_at_least("2"),
        suited_high_low("A", "9"),
        suited_high_low("K", "2"),
        suited_high_low("Q", "2"),
        suited_high_low("J", "7"),
        suited_high_low("T", "7"),
        suited_high_low("9", "7"),
        offsuit_high_low("A", "9"),
        offsuit_high_low("K", "T"),
        offsuit_high_low("Q", "T"),
        frozenset({"JTo"}),
    ),
)

_BB_VS_CO = DefendRange(
    three_bet=union(
        pairs_at_least("7"),
        frozenset({"A8s", "A9s", "ATs", "AJs", "AQs", "AKs", "AJo", "AQo"}),
        suited_high_low("A", "2", high_is_ace=True),
        suited_high_low("J", "8"),
        suited_high_low("T", "8"),
        suited_high_low("9", "7"),
        suited_high_low("8", "6"),
    ),
    call=union(
        pairs_at_least("2"),
        suited_high_low("A", "7"),
        suited_high_low("K", "2"),
        suited_high_low("Q", "2"),
        suited_high_low("J", "2"),
        suited_high_low("T", "6"),
        suited_high_low("9", "6"),
        offsuit_high_low("A", "9"),
        offsuit_high_low("K", "9"),
        offsuit_high_low("Q", "9"),
        frozenset({"T9o", "98o"}),
    ),
)

_BB_VS_BTN = DefendRange(
    three_bet=union(
        pairs_at_least("6"),
        suited_aces(),
        offsuit_high_low("A", "T"),
        offsuit_high_low("K", "J"),
        suited_high_low("K", "2"),
        suited_high_low("Q", "2"),
        suited_connectors_down_to("4"),
    ),
    call=union(
        all_pairs(),
        suited_high_low("K", "9"),
        suited_high_low("Q", "9"),
        suited_high_low("J", "9"),
        suited_high_low("T", "9"),
        offsuit_high_low("A", "2"),
        offsuit_high_low("K", "9"),
        offsuit_high_low("Q", "9"),
        offsuit_high_low("J", "9"),
        frozenset({"T9o", "98o", "87o"}),
    ),
)

_BB_VS_SB = DefendRange(
    three_bet=union(
        pairs_at_least("6"),
        suited_aces(),
        offsuit_high_low("A", "T"),
        offsuit_high_low("K", "J"),
        suited_high_low("K", "2"),
        suited_high_low("Q", "2"),
        suited_connectors_down_to("3"),
    ),
    call=union(
        all_pairs(),
        suited_high_low("K", "2"),
        suited_high_low("Q", "2"),
        suited_high_low("J", "2"),
        suited_high_low("T", "2"),
        offsuit_high_low("A", "2"),
        offsuit_high_low("K", "5"),
        offsuit_high_low("Q", "7"),
        offsuit_high_low("J", "7"),
        frozenset({"T9o", "98o", "87o", "76o", "65o"}),
    ),
)

BB_DEFEND: dict[OpenerChartBucket, DefendRange] = {
    "UTG_UTG1": _BB_VS_UTG_UTG1,
    "UTG2": _BB_VS_UTG2,
    "LJ": _BB_VS_LJ,
    "HJ": _BB_VS_HJ,
    "CO": _BB_VS_CO,
    "BTN": _BB_VS_BTN,
    "SB": _BB_VS_SB,
}

# SB vs open (PDF page 7 — Facing RFI: Small Blind).
_SB_VS_UTG_UTG1 = DefendRange(
    three_bet=union(
        frozenset({"AA", "KK", "QQ", "AKs"}),
        frozenset({"A5s", "A4s", "KTs", "QTs", "JTs"}),
    ),
    call=union(
        pairs_between("7", "J"),
        frozenset({"AQs", "AJs", "ATs", "KQs", "KJs", "QJs", "AKo"}),
    ),
)

_SB_VS_UTG2 = DefendRange(
    three_bet=union(
        frozenset({"AA", "KK", "QQ", "AKs"}),
        frozenset({"A5s", "A4s", "KTs", "QTs", "JTs"}),
    ),
    call=union(
        pairs_between("6", "J"),
        suited_high_low("A", "9"),
        suited_high_low("K", "T"),
        frozenset({"QJs", "JTs", "AKo", "AQo"}),
    ),
)

_SB_VS_LJ = DefendRange(
    three_bet=union(
        pairs_at_least("J"),
        frozenset({"AKs", "AQs"}),
        ace_blockers_suited(),
        frozenset({"KJs", "KTs", "QTs", "JTs", "T9s", "98s", "87s"}),
    ),
    call=union(
        pairs_between("5", "T"),
        suited_high_low("A", "9"),
        frozenset({"KQs", "QJs", "76s", "AKo", "AQo"}),
    ),
)

_SB_VS_HJ = DefendRange(
    three_bet=union(
        pairs_at_least("J"),
        frozenset({"AKs", "AQs"}),
        ace_blockers_suited(),
        suited_high_low("K", "9"),
        frozenset({"QTs", "JTs", "T9s", "98s", "87s", "76s", "65s", "54s"}),
    ),
    call=union(
        pairs_between("4", "T"),
        suited_high_low("A", "8"),
        frozenset({"KQs", "QJs", "AKo", "AQo", "AJo"}),
    ),
)

_SB_VS_CO = DefendRange(
    three_bet=union(
        pairs_at_least("T"),
        frozenset({"AKs", "AJs", "AQs", "KQs", "AKo", "AQo"}),
        suited_high_low("A", "2", high_is_ace=True),
        suited_high_low("K", "2"),
        suited_high_low("Q", "6"),
        suited_high_low("J", "8"),
        suited_high_low("T", "8"),
        suited_connectors_down_to("4"),
        frozenset({"AJo", "KQo"}),
    ),
    call=frozenset(),
)

_SB_VS_BTN = DefendRange(
    three_bet=union(
        pairs_at_least("9"),
        frozenset({"AKs", "ATs", "AJs", "AQs", "KQs", "KJs", "QJs", "AKo", "AJo", "KQo"}),
        suited_high_low("A", "2", high_is_ace=True),
        suited_high_low("K", "2"),
        suited_high_low("Q", "2"),
        suited_high_low("J", "5"),
        suited_high_low("T", "6"),
        suited_connectors_down_to("3"),
        frozenset({"ATo", "KJo", "KTo", "QJo", "QTo", "JTo"}),
    ),
    call=frozenset(),
)

SB_DEFEND: dict[OpenerChartBucket, DefendRange] = {
    "UTG_UTG1": _SB_VS_UTG_UTG1,
    "UTG2": _SB_VS_UTG2,
    "LJ": _SB_VS_LJ,
    "HJ": _SB_VS_HJ,
    "CO": _SB_VS_CO,
    "BTN": _SB_VS_BTN,
}

# In-position defense vs open (PDF Facing RFI EP/MP, CO, BTN).
_MID_DEFEND: dict[tuple[Position8, OpenerChartBucket], DefendRange] = {
  # EP/MP (page 4)
    ("UTG1", "UTG_UTG1"): _ep_vs_utg_bucket(),
    ("LJ", "UTG_UTG1"): _lj_vs_utg_bucket(),
    ("LJ", "UTG2"): _lj_vs_utg2(),
    ("HJ", "UTG_UTG1"): _lj_vs_utg_bucket(),
    ("HJ", "UTG2"): _hj_vs_utg2(),
    ("HJ", "LJ"): _hj_vs_lj(),
    # CO (page 5)
    ("CO", "UTG_UTG1"): _co_vs_utg_bucket(),
    ("CO", "UTG2"): _co_vs_utg2(),
    ("CO", "LJ"): _co_vs_lj(),
    ("CO", "HJ"): _co_vs_hj(),
    # BTN (page 6)
    ("BTN", "UTG_UTG1"): _btn_vs_utg_bucket(),
    ("BTN", "UTG2"): _btn_vs_utg2(),
    ("BTN", "LJ"): _btn_vs_lj(),
    ("BTN", "HJ"): _btn_vs_hj(),
    ("BTN", "CO"): _btn_vs_co(),
}


def should_rfi(position: Position8, cards: list[str]) -> bool:
    key = hole_cards_key(cards)
    if not key or position not in RFI_RAISE:
        return False
    return key in RFI_RAISE[position]


def facing_rfi_action(
    hero_pos: Position8,
    opener_bucket: OpenerChartBucket,
    cards: list[str],
) -> str:
    key = hole_cards_key(cards)
    if not key:
        return "fold"
    dr: DefendRange | None = None
    if hero_pos == "BB":
        dr = BB_DEFEND.get(opener_bucket)
    elif hero_pos == "SB":
        dr = SB_DEFEND.get(opener_bucket)
    else:
        dr = _MID_DEFEND.get((hero_pos, opener_bucket))
    if dr is None:
        return "fold"
    return dr.action(key)