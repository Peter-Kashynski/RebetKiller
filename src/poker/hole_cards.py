from __future__ import annotations

from src.poker.hand_strength import card_rank

_RANK_CHARS = "23456789TJQKA"


def _rank_char(rank: int) -> str:
    if 2 <= rank <= 9:
        return str(rank)
    return _RANK_CHARS[rank - 2]


def hole_cards_key(cards: list[str]) -> str | None:
    """Canonical preflop label: AKs, AKo, TT."""
    if len(cards) != 2:
        return None
    r1 = card_rank(cards[0])
    r2 = card_rank(cards[1])
    if r1 is None or r2 is None:
        return None
    s1 = cards[0].strip()[-1].lower()
    s2 = cards[1].strip()[-1].lower()
    high, low = (r1, r2) if r1 >= r2 else (r2, r1)
    if high == low:
        return f"{_rank_char(high)}{_rank_char(low)}"
    suited = s1 == s2
    return f"{_rank_char(high)}{_rank_char(low)}{'s' if suited else 'o'}"