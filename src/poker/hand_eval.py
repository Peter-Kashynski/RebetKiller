"""Lightweight made-hand detection for pairs/AK bot."""

from __future__ import annotations

from collections import Counter

from src.poker.hand_strength import card_rank


def pocket_pair_rank(hole_cards: list[str]) -> int | None:
    if len(hole_cards) != 2:
        return None
    r1, r2 = card_rank(hole_cards[0]), card_rank(hole_cards[1])
    if r1 is None or r2 is None or r1 != r2:
        return None
    return r1


def has_flopped_set(*, hole_cards: list[str], board_cards: list[str]) -> bool:
    pr = pocket_pair_rank(hole_cards)
    if pr is None or len(board_cards) < 3:
        return False
    return pr in _board_ranks(board_cards)


def has_set_on_board(*, hole_cards: list[str], board_cards: list[str]) -> bool:
    pr = pocket_pair_rank(hole_cards)
    if pr is None:
        return False
    return pr in _board_ranks(board_cards)


def _board_ranks(board_cards: list[str]) -> list[int]:
    return [r for c in board_cards if (r := card_rank(c)) is not None]


def _all_cards(hole_cards: list[str], board_cards: list[str]) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    for c in hole_cards + board_cards:
        r = card_rank(c)
        if r is None or len(c) < 2:
            continue
        out.append((r, c.strip()[-1].lower()))
    return out


def has_full_house_or_better(*, hole_cards: list[str], board_cards: list[str]) -> bool:
    cards = _all_cards(hole_cards, board_cards)
    if len(cards) < 5:
        return False
    rank_counts = Counter(r for r, _ in cards)
    counts = sorted(rank_counts.values(), reverse=True)
    if counts[0] >= 4:
        return True
    if counts[0] >= 3 and len(counts) > 1 and counts[1] >= 2:
        return True
    return False


def has_made_straight(*, hole_cards: list[str], board_cards: list[str]) -> bool:
    hole_r = {card_rank(c) for c in hole_cards if card_rank(c) is not None}
    all_r = hole_r | set(_board_ranks(board_cards))
    if len(all_r) < 5 or not hole_r:
        return False
    sequences: list[set[int]] = []
    for low in range(2, 11):
        sequences.append(set(range(low, low + 5)))
    sequences.append({14, 2, 3, 4, 5})
    for seq in sequences:
        if seq <= all_r and seq & hole_r:
            return True
    return False


def has_made_flush(*, hole_cards: list[str], board_cards: list[str]) -> bool:
    cards = _all_cards(hole_cards, board_cards)
    by_suit: dict[str, list[int]] = {}
    hole_suits = {c.strip()[-1].lower() for c in hole_cards if len(c) >= 2}
    for r, s in cards:
        by_suit.setdefault(s, []).append(r)
    for suit, rs in by_suit.items():
        if len(rs) >= 5 and suit in hole_suits:
            return True
    return False


def hero_pair_rank(*, hole_cards: list[str], board_cards: list[str]) -> int | None:
    """Rank of paired hand using at least one hole card (not board-only)."""
    hole = [card_rank(c) for c in hole_cards]
    board = _board_ranks(board_cards)
    if None in hole or not hole:
        return None
    if hole[0] == hole[1]:
        if hole[0] in board:
            return hole[0]
        return hole[0]  # overpair
    for r in hole:
        if r is not None and r in board:
            return r
    return None


def ak_straight_on_four_flush_no_blocker(
    *,
    hole_cards: list[str],
    board_cards: list[str],
) -> bool:
    from src.poker.board_texture import four_to_flush

    key = hole_cards_key_simple(hole_cards)
    if key not in {"AKs", "AKo"}:
        return False
    if not four_to_flush(board_cards):
        return False
    if has_made_flush(hole_cards=hole_cards, board_cards=board_cards):
        return False
    if not has_made_straight(hole_cards=hole_cards, board_cards=board_cards):
        return False
    flush_suit = _dominant_suit(board_cards)
    if not flush_suit:
        return False
    for c in hole_cards:
        if len(c) >= 2 and c.strip()[-1].lower() == flush_suit:
            return False
    return True


def hole_cards_key_simple(hole_cards: list[str]) -> str | None:
    from src.poker.hole_cards import hole_cards_key

    return hole_cards_key(hole_cards)


def hero_suited_suit(hole_cards: list[str]) -> str | None:
    if len(hole_cards) != 2:
        return None
    s1 = hole_cards[0].strip()[-1].lower() if len(hole_cards[0]) >= 2 else ""
    s2 = hole_cards[1].strip()[-1].lower() if len(hole_cards[1]) >= 2 else ""
    if not s1 or s1 != s2:
        return None
    return s1


def _suit_count_on_board(board_cards: list[str], suit: str) -> int:
    n = 0
    for c in board_cards:
        if len(c) >= 2 and c.strip()[-1].lower() == suit:
            n += 1
    return n


def _double_pair_flush_out_discount(
    *,
    board_cards: list[str],
    suit: str,
    hole_cards: list[str],
) -> int:
    """Flush outs that pair a singleton while the board already has a pair."""
    ranks = [r for c in board_cards if (r := card_rank(c)) is not None]
    if not ranks:
        return 0
    rank_counts = Counter(ranks)
    if sum(1 for c in rank_counts.values() if c >= 2) < 1:
        return 0
    visible_suit_ranks: set[int] = set()
    for c in hole_cards + board_cards:
        if len(c) >= 2 and c.strip()[-1].lower() == suit:
            r = card_rank(c)
            if r is not None:
                visible_suit_ranks.add(r)
    discount = 0
    for r in range(2, 15):
        if r in visible_suit_ranks:
            continue
        if rank_counts.get(r, 0) == 1:
            discount += 1
    return discount


def flush_draw_outs(*, hole_cards: list[str], board_cards: list[str]) -> int:
    """Front-door flush draw outs (0 if none). No backdoor-only draws."""
    if has_made_flush(hole_cards=hole_cards, board_cards=board_cards):
        return 0
    suit = hero_suited_suit(hole_cards)
    if suit is None:
        return 0
    on_board = _suit_count_on_board(board_cards, suit)
    n_board = len(board_cards)
    raw = 0
    if on_board == 2 and n_board in (3, 4):
        raw = 13 - 4
    elif n_board == 4 and on_board == 3:
        raw = 13 - 5
    if raw <= 0:
        return 0
    discount = _double_pair_flush_out_discount(
        board_cards=board_cards,
        suit=suit,
        hole_cards=hole_cards,
    )
    return max(0, raw - discount)


def has_front_door_flush_draw(*, hole_cards: list[str], board_cards: list[str]) -> bool:
    return flush_draw_outs(hole_cards=hole_cards, board_cards=board_cards) > 0


def hero_flush_blocker_tier(*, hole_cards: list[str], board_cards: list[str]) -> str:
    """'ace', 'king', or 'low' for a made flush; 'none' if no flush."""
    if not has_made_flush(hole_cards=hole_cards, board_cards=board_cards):
        return "none"
    suit = hero_suited_suit(hole_cards)
    if suit is None:
        return "low"
    hole_ranks: list[int] = []
    for c in hole_cards:
        if len(c) >= 2 and c.strip()[-1].lower() == suit:
            r = card_rank(c)
            if r is not None:
                hole_ranks.append(r)
    if 14 in hole_ranks:
        return "ace"
    if 13 in hole_ranks:
        return "king"
    return "low"


def _rank_visible_count(rank: int, hole_cards: list[str], board_cards: list[str]) -> int:
    n = 0
    for c in hole_cards + board_cards:
        if card_rank(c) == rank:
            n += 1
    return n


def _straight_out_cards_remaining(
    rank: int, hole_cards: list[str], board_cards: list[str]
) -> int:
    return max(0, 4 - _rank_visible_count(rank, hole_cards, board_cards))


def _hole_pair_rank_with_board(
    hole_cards: list[str], board_cards: list[str]
) -> int | None:
    board_r = set(_board_ranks(board_cards))
    hole_r = [card_rank(c) for c in hole_cards if card_rank(c) is not None]
    for r in hole_r:
        if r in board_r:
            return r
    return None


def _oesd_endpoint_ranks(
    hole_cards: list[str], board_cards: list[str]
) -> set[int] | None:
    """Open-ended endpoints when hero qualifies; otherwise None (not empty set)."""
    if has_made_straight(hole_cards=hole_cards, board_cards=board_cards):
        return None
    n_board = len(board_cards)
    if n_board not in (3, 4):
        return None
    hole_r = {card_rank(c) for c in hole_cards if card_rank(c) is not None}
    if len(hole_r) != 2:
        return None
    board_r = set(_board_ranks(board_cards))
    all_r = hole_r | board_r
    paired = _hole_pair_rank_with_board(hole_cards, board_cards)
    endpoint_ranks: set[int] = set()
    found_qualifying = False
    for start in range(2, 11):
        run = set(range(start, start + 4))
        if not run <= all_r:
            continue
        if hole_r - run:
            continue
        if paired is not None and max(hole_r) != max(run):
            continue
        low_out = 14 if start == 2 else start - 1
        high_out = start + 4
        if low_out not in all_r and high_out not in all_r:
            found_qualifying = True
            endpoint_ranks.add(low_out)
            endpoint_ranks.add(high_out)
    if not found_qualifying:
        return None
    return endpoint_ranks


def connector_straight_draw_qualifies(
    *, hole_cards: list[str], board_cards: list[str]
) -> bool:
    return _oesd_endpoint_ranks(hole_cards, board_cards) is not None


def _straight_out_creates_four_liner_without_nut(
    *, hole_cards: list[str], board_cards: list[str], completing_rank: int
) -> bool:
    """True when hitting this rank makes a 4-in-a-row board hero does not nut."""
    from src.poker.board_texture import (
        board_four_contiguous_straight,
        hero_holds_four_straight_top,
    )

    if 2 <= completing_rank <= 9:
        face = str(completing_rank)
    else:
        face = {10: "T", 11: "J", 12: "Q", 13: "K", 14: "A"}[completing_rank]
    new_board = list(board_cards) + [f"{face}s"]
    if not has_made_straight(hole_cards=hole_cards, board_cards=new_board):
        return False
    if not board_four_contiguous_straight(new_board):
        return False
    return not hero_holds_four_straight_top(hole_cards, new_board)


def straight_draw_outs(*, hole_cards: list[str], board_cards: list[str]) -> int:
    """Open-ended outs; both hole cards in the run; pair+draw needs top of run."""
    endpoints = _oesd_endpoint_ranks(hole_cards, board_cards)
    if not endpoints:
        return 0
    outs = 0
    for r in endpoints:
        if _straight_out_creates_four_liner_without_nut(
            hole_cards=hole_cards, board_cards=board_cards, completing_rank=r
        ):
            continue
        outs += _straight_out_cards_remaining(r, hole_cards, board_cards)
    return outs


def _straight_five_rank_sets() -> list[set[int]]:
    sets = [{14, 2, 3, 4, 5}]
    for start in range(2, 11):
        sets.append(set(range(start, start + 5)))
    return sets


def gutshot_straight_draw_outs(
    *, hole_cards: list[str], board_cards: list[str]
) -> int:
    """Single-card straight outs (e.g. wheel gutshot); both hole cards in the run."""
    if has_made_straight(hole_cards=hole_cards, board_cards=board_cards):
        return 0
    if straight_draw_outs(hole_cards=hole_cards, board_cards=board_cards) > 0:
        return 0
    n_board = len(board_cards)
    if n_board not in (3, 4):
        return 0
    hole_r = {card_rank(c) for c in hole_cards if card_rank(c) is not None}
    if len(hole_r) != 2:
        return 0
    all_r = hole_r | set(_board_ranks(board_cards))
    paired = _hole_pair_rank_with_board(hole_cards, board_cards)
    completing_ranks: set[int] = set()
    for run in _straight_five_rank_sets():
        if not hole_r <= run:
            continue
        missing = run - all_r
        if len(missing) != 1:
            continue
        if paired is not None and max(hole_r) != max(run):
            continue
        completing = next(iter(missing))
        if _straight_out_creates_four_liner_without_nut(
            hole_cards=hole_cards, board_cards=board_cards, completing_rank=completing
        ):
            continue
        completing_ranks.add(completing)
    outs = 0
    for r in completing_ranks:
        outs += _straight_out_cards_remaining(r, hole_cards, board_cards)
    return outs


def has_open_ended_straight_draw(*, hole_cards: list[str], board_cards: list[str]) -> bool:
    return connector_straight_draw_qualifies(
        hole_cards=hole_cards, board_cards=board_cards
    )


def _suit_out_cards_remaining(
    rank: int, suit: str, hole_cards: list[str], board_cards: list[str]
) -> int:
    visible = 0
    for c in hole_cards + board_cards:
        if len(c) < 2:
            continue
        if card_rank(c) == rank and c.strip()[-1].lower() == suit:
            visible += 1
    return max(0, 1 - visible)


def straight_flush_draw_overlap_outs(
    *, hole_cards: list[str], board_cards: list[str]
) -> int:
    """Outs that complete both flush and straight (hero-suited cards only)."""
    suit = hero_suited_suit(hole_cards)
    if suit is None or flush_draw_outs(hole_cards=hole_cards, board_cards=board_cards) <= 0:
        return 0
    endpoints = _oesd_endpoint_ranks(hole_cards, board_cards)
    if not endpoints:
        return 0
    overlap = 0
    for r in endpoints:
        if _straight_out_cards_remaining(r, hole_cards, board_cards) > 0:
            overlap += _suit_out_cards_remaining(r, suit, hole_cards, board_cards)
    return overlap


def speculative_combo_draw_outs(
    *, hole_cards: list[str], board_cards: list[str]
) -> int:
    """Flush + straight outs (OESD or gutshot), deduped when flush + straight."""
    flush_o = flush_draw_outs(hole_cards=hole_cards, board_cards=board_cards)
    straight_o = straight_draw_outs(hole_cards=hole_cards, board_cards=board_cards)
    gutshot_o = gutshot_straight_draw_outs(
        hole_cards=hole_cards, board_cards=board_cards
    )
    straight_total = straight_o + gutshot_o
    if straight_total > 0 and flush_o > 0:
        return straight_total + flush_o - straight_flush_draw_overlap_outs(
            hole_cards=hole_cards, board_cards=board_cards
        )
    return straight_total + flush_o


def flush_draw_hit_probability(*, cards_to_come: int, outs: int) -> float:
    """P(hit) with `outs` in a 47- or 46-card unseen deck (flop / turn)."""
    if outs <= 0 or cards_to_come <= 0:
        return 0.0
    if cards_to_come == 1:
        deck = 46
        return outs / deck
    if cards_to_come == 2:
        miss = 1.0
        deck = 47
        for i in range(2):
            miss *= (deck - outs - i) / (deck - i)
        return 1.0 - miss
    return 0.0


def _dominant_suit(board_cards: list[str]) -> str | None:
    counts: dict[str, int] = {}
    for c in board_cards:
        if len(c) < 2:
            continue
        s = c.strip()[-1].lower()
        counts[s] = counts.get(s, 0) + 1
    if not counts:
        return None
    suit, n = max(counts.items(), key=lambda x: x[1])
    return suit if n >= 3 else None