"""HU NLHE ~100bb preflop approximations (chart-style, O(1) lookup)."""

from __future__ import annotations

from src.poker.hole_cards import hole_cards_key

# SB first-in: raise-or-fold (no limp) — ~wide GTO-ish open
_SB_OPEN_RAISE: frozenset[str] = frozenset(
    {
        # pairs
        *[f"{_r}{_r}" for _r in "23456789TJQKA"],
        # suited aces
        *[f"A{r}s" for r in "23456789"],
        # offsuit aces
        *[f"A{r}o" for r in "56789"],
        "ATo",
        "AJo",
        "AQo",
        "AKo",
        # broadways suited
        "K2s",
        "K3s",
        "K4s",
        "K5s",
        "K6s",
        "K7s",
        "K8s",
        "K9s",
        "KTs",
        "KJs",
        "KQs",
        "Q5s",
        "Q6s",
        "Q7s",
        "Q8s",
        "Q9s",
        "QTs",
        "QJs",
        "J7s",
        "J8s",
        "J9s",
        "JTs",
        "T7s",
        "T8s",
        "T9s",
        "97s",
        "98s",
        "87s",
        "76s",
        "65s",
        "54s",
        # offsuit kings/queens
        "K9o",
        "KTo",
        "KJo",
        "KQo",
        "Q9o",
        "QTo",
        "QJo",
        "J9o",
        "JTo",
    }
)

_BB_VS_RAISE_3BET: frozenset[str] = frozenset(
    {
        "TT",
        "JJ",
        "QQ",
        "KK",
        "AA",
        "AJs",
        "AQs",
        "AKs",
        "AQo",
        "AKo",
        "KQs",
    }
)

_BB_VS_RAISE_CALL: frozenset[str] = frozenset(
    {
        "22",
        "33",
        "44",
        "55",
        "66",
        "77",
        "88",
        "99",
        "ATs",
        "A9s",
        "A8s",
        "A7s",
        "A6s",
        "A5s",
        "A4s",
        "A3s",
        "A2s",
        "AJo",
        "ATo",
        "A9o",
        "KJs",
        "KTs",
        "K9s",
        "K8s",
        "K7s",
        "QJs",
        "QTs",
        "Q9s",
        "JTs",
        "J9s",
        "T9s",
        "T8s",
        "98s",
        "87s",
        "76s",
        "65s",
        "54s",
        "KQo",
        "QJo",
        "JTo",
    }
)

_BB_VS_LIMP_RAISE: frozenset[str] = frozenset(
    {
        "88",
        "99",
        "TT",
        "JJ",
        "QQ",
        "KK",
        "AA",
        "A9s",
        "ATs",
        "AJs",
        "AQs",
        "AKs",
        "A9o",
        "ATo",
        "AJo",
        "AQo",
        "AKo",
        "KTs",
        "KJs",
        "KQs",
        "QTs",
        "QJs",
        "JTs",
        "T9s",
        "98s",
        "87s",
        "KQo",
        "QJo",
    }
)


def sb_should_open_raise(cards: list[str]) -> bool:
    key = hole_cards_key(cards)
    return key is not None and key in _SB_OPEN_RAISE


def bb_vs_raise_action(cards: list[str]) -> str:
    key = hole_cards_key(cards)
    if not key:
        return "fold"
    if key in _BB_VS_RAISE_3BET:
        return "3bet"
    if key in _BB_VS_RAISE_CALL:
        return "call"
    return "fold"


def bb_vs_limp_action(cards: list[str]) -> str:
    key = hole_cards_key(cards)
    if not key:
        return "check"
    if key in _BB_VS_LIMP_RAISE:
        return "raise"
    return "check"