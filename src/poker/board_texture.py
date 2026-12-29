"""Board texture helpers for pairs/AK strategy."""

from __future__ import annotations

from collections import Counter

from src.poker.hand_strength import card_rank

_RANKS = list(range(2, 15))


def _board_ranks(board_cards: list[str]) -> list[int]:
    out: list[int] = []
    for c in board_cards:
        r = card_rank(c)
        if r is not None:
            out.append(r)
    return out


def four_to_flush(board_cards: list[str]) -> bool:
    """True when four or more board cards share a suit."""
    if len(board_cards) < 4:
        return False
    counts: dict[str, int] = {}
    for c in board_cards:
        if len(c) < 2:
            continue
        suit = c.strip()[-1].lower()
        counts[suit] = counts.get(suit, 0) + 1
    return max(counts.values(), default=0) >= 4


def four_to_straight(board_cards: list[str]) -> bool:
    """True when four board ranks sit inside some five-rank straight window."""
    ranks = set(_board_ranks(board_cards))
    if len(ranks) < 4:
        return False
    all_r = set(ranks)
    if 14 in all_r:
        all_r.add(1)
    windows: list[set[int]] = []
    for low in range(1, 11):
        windows.append({low, low + 1, low + 2, low + 3, low + 4})
    for w in windows:
        in_w = w & ranks
        if len(in_w) >= 4:
            return True
        if 14 in ranks and 1 in w and len((w | {14}) & (ranks | set())) >= 4:
            alt = {r if r != 14 else 1 for r in ranks}
            if len(w & alt) >= 4:
                return True
    for w in windows:
        alt = {1 if r == 14 else r for r in ranks}
        if len(w & alt) >= 4:
            return True
    return False


def _board_rank_variants(board_cards: list[str]) -> list[list[int]]:
    ranks = sorted(set(_board_ranks(board_cards)))
    if not ranks:
        return []
    out = [ranks]
    if 14 in ranks:
        out.append(sorted({1 if r == 14 else r for r in ranks}))
    return out


def board_four_contiguous_straight(board_cards: list[str]) -> bool:
    """Four board ranks in a row (e.g. 6789), not scattered ace-wheel fragments."""
    for ranks in _board_rank_variants(board_cards):
        if len(ranks) < 4:
            continue
        for i in range(len(ranks) - 3):
            if ranks[i + 3] - ranks[i] == 3:
                return True
    return False


def four_contiguous_straight_nut_rank(board_cards: list[str]) -> int | None:
    """Top completing rank when the board shows four consecutive ranks."""
    if not board_four_contiguous_straight(board_cards):
        return None
    nuts: list[int] = []
    for ranks in _board_rank_variants(board_cards):
        if len(ranks) < 4:
            continue
        for i in range(len(ranks) - 3):
            if ranks[i + 3] - ranks[i] == 3:
                high = ranks[i + 3]
                nut = 5 if high == 4 and 1 in ranks else high + 1
                if nut <= 14:
                    nuts.append(nut)
    return max(nuts) if nuts else None


def hero_holds_four_straight_top(
    hole_cards: list[str], board_cards: list[str]
) -> bool:
    """True when board is not 4-in-a-row straight or hero holds the nut end card."""
    nut = four_contiguous_straight_nut_rank(board_cards)
    if nut is None:
        return True
    hole_r = {r for c in hole_cards if (r := card_rank(c)) is not None}
    return nut in hole_r


def board_has_overcard_to_pair(board_cards: list[str], pair_rank: int) -> bool:
    ranks = _board_ranks(board_cards)
    return any(r > pair_rank for r in ranks)


def board_double_paired(board_cards: list[str]) -> bool:
    """Two or more distinct paired ranks on the board."""
    counts = Counter(_board_ranks(board_cards))
    return sum(1 for c in counts.values() if c >= 2) >= 2


def board_has_paired_rank(board_cards: list[str]) -> bool:
    """True when at least one rank appears twice on the board."""
    counts = Counter(_board_ranks(board_cards))
    return any(c >= 2 for c in counts.values())


def _board_ranks_by_suit(board_cards: list[str]) -> dict[str, set[int]]:
    out: dict[str, set[int]] = {}
    for c in board_cards:
        if len(c) < 2:
            continue
        suit = c.strip()[-1].lower()
        r = card_rank(c)
        if r is None:
            continue
        out.setdefault(suit, set()).add(r)
    return out


def _rank_set_with_wheel(ranks: set[int]) -> set[int]:
    if 14 in ranks:
        return ranks | {1}
    return ranks


def four_to_straight_flush(board_cards: list[str]) -> bool:
    """Four board cards in one suit within a five-rank SF window (OE / one-gap)."""
    if len(board_cards) < 4:
        return False
    by_suit = _board_ranks_by_suit(board_cards)
    for ranks in by_suit.values():
        if len(ranks) < 4:
            continue
        rset = _rank_set_with_wheel(ranks)
        for low in range(1, 11):
            window = {low, low + 1, low + 2, low + 3, low + 4}
            if len(window & rset) >= 4:
                return True
    return False


def four_flush_on_board_of_suit(board_cards: list[str], suit: str) -> bool:
    n = 0
    for c in board_cards:
        if len(c) >= 2 and c.strip()[-1].lower() == suit:
            n += 1
    return n >= 4


def _card_suit(card: str) -> str | None:
    s = card.strip()
    if len(s) < 2:
        return None
    return s[-1].lower()


def board_completed_flush(board_cards: list[str]) -> bool:
    """True when five board cards share one suit."""
    if len(board_cards) < 5:
        return False
    suits = [_card_suit(c) for c in board_cards]
    if any(s is None for s in suits):
        return False
    return len(set(suits)) == 1


def board_completed_straight(board_cards: list[str]) -> bool:
    """True when five board cards make a straight, including the wheel."""
    ranks = _board_ranks(board_cards)
    if len(board_cards) < 5 or len(set(ranks)) < 5:
        return False
    uniq = set(ranks)
    if uniq == {14, 2, 3, 4, 5}:
        return True
    ordered = sorted(uniq)
    return ordered[-1] - ordered[0] == 4 and len(ordered) == 5


def card_completes_board_one_line(card: str, board_cards: list[str]) -> bool:
    """True when this card finishes a board flush or straight, or turns the
    board into a four-to-a-straight one-liner (e.g. our 9 on T-J-Q or J-Q-K,
    or our 8 on 5-6-7), so our set is not a clean out."""
    new_board = list(board_cards) + [card]
    if board_completed_flush(new_board) or board_completed_straight(new_board):
        return True
    return not four_to_straight(board_cards) and four_to_straight(new_board)