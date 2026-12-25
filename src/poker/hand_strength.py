from __future__ import annotations

_RANK_MAP = {
    "2": 2,
    "3": 3,
    "4": 4,
    "5": 5,
    "6": 6,
    "7": 7,
    "8": 8,
    "9": 9,
    "T": 10,
    "10": 10,
    "J": 11,
    "Q": 12,
    "K": 13,
    "A": 14,
}


def card_rank(card: str) -> int | None:
    s = card.strip().upper()
    if len(s) < 2:
        return None
    if s.startswith("10"):
        return _RANK_MAP["10"]
    return _RANK_MAP.get(s[0])


def has_at_least_pair(*, hero_hole_cards: list[str], board_cards: list[str]) -> bool:
    """True if hero's best five-card hand is at least one pair (uses hole + board)."""
    ranks: list[int] = []
    for card in hero_hole_cards + board_cards:
        r = card_rank(card)
        if r is not None:
            ranks.append(r)
    if len(hero_hole_cards) < 2:
        return False
    if len(ranks) < 2:
        return False
    counts: dict[int, int] = {}
    for r in ranks:
        counts[r] = counts.get(r, 0) + 1
    return max(counts.values()) >= 2