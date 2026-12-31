"""Lightweight made-hand detection for pairs/AK bot."""

from __future__ import annotations

from collections import Counter
from itertools import combinations

from src.poker.hand_strength import card_rank
from src.poker.board_texture import board_double_paired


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


_SET_MINE_RANK_FACE = {
    10: "10",
    11: "J",
    12: "Q",
    13: "K",
    14: "A",
}
_SET_MINE_SUITS = ("s", "h", "d", "c")


def _card_key(card: str) -> tuple[int, str] | None:
    rank = card_rank(card)
    if rank is None or len(card.strip()) < 2:
        return None
    return rank, card.strip()[-1].lower()


def clean_set_mine_outs(*, hole_cards: list[str], board_cards: list[str]) -> int:
    """Remaining pair cards that make a set without completing a board one-liner."""
    from src.poker.board_texture import card_completes_board_one_line

    pr = pocket_pair_rank(hole_cards)
    if pr is None:
        return 0
    seen = {
        key
        for c in hole_cards + board_cards
        if (key := _card_key(c)) is not None
    }
    face = _SET_MINE_RANK_FACE.get(pr, str(pr))
    outs = 0
    for suit in _SET_MINE_SUITS:
        if (pr, suit) in seen:
            continue
        card = f"{face}{suit}"
        if card_completes_board_one_line(card, board_cards):
            continue
        outs += 1
    return outs


def hero_pocket_overpair(*, hole_cards: list[str], board_cards: list[str]) -> bool:
    """Pocket pair above all board ranks and not a set."""
    pr = pocket_pair_rank(hole_cards)
    if pr is None:
        return False
    board = _board_ranks(board_cards)
    if not board:
        return False
    if pr in board:
        return False
    return pr > max(board)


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


def board_trips_rank(board_cards: list[str]) -> int | None:
    """Rank that appears three or more times on the board, else None."""
    counts = Counter(_board_ranks(board_cards))
    trips = [r for r, c in counts.items() if c >= 3]
    if not trips:
        return None
    return max(trips)


def board_quads_chop_river(board_cards: list[str]) -> bool:
    """River board is quads plus the highest possible kicker, so every hand chops."""
    if len(board_cards) < 5:
        return False
    ranks = _board_ranks(board_cards)
    counts = Counter(ranks)
    quads = [r for r, c in counts.items() if c >= 4]
    if not quads:
        return False
    quad_rank = max(quads)
    kickers = [r for r in ranks if r != quad_rank]
    if not kickers:
        return False
    best_kicker = 13 if quad_rank == 14 else 14
    return max(kickers) >= best_kicker


def trips_board_side_ranks(board_cards: list[str]) -> list[int]:
    """Non-trips board ranks, highest first."""
    trips = board_trips_rank(board_cards)
    if trips is None:
        return []
    sides = sorted({r for r in _board_ranks(board_cards) if r != trips}, reverse=True)
    return sides


def hero_trips_board_boat_pair_rank(
    *,
    hole_cards: list[str],
    board_cards: list[str],
) -> int | None:
    """Pair rank of hero's full house on a trips board, or None."""
    trips = board_trips_rank(board_cards)
    if trips is None:
        return None
    hero = hero_full_house_trips_pair(hole_cards=hole_cards, board_cards=board_cards)
    if hero is None or hero[0] != trips:
        return None
    return hero[1]


def trips_board_boat_tier(
    *,
    hole_cards: list[str],
    board_cards: list[str],
) -> str | None:
    """'top', 'second', or 'worse' boat on a trips board; None if no boat."""
    pair = hero_trips_board_boat_pair_rank(
        hole_cards=hole_cards, board_cards=board_cards
    )
    if pair is None:
        return None
    sides = trips_board_side_ranks(board_cards)
    if sides and pair == sides[0]:
        return "top"
    if len(sides) >= 2 and pair == sides[1]:
        return "second"
    return "worse"


def trips_board_boat_invulnerable(
    *,
    hole_cards: list[str],
    board_cards: list[str],
) -> bool:
    """Top boat whose pair rank cannot be overtaken by a later board card."""
    if trips_board_boat_tier(hole_cards=hole_cards, board_cards=board_cards) != "top":
        return False
    pair = hero_trips_board_boat_pair_rank(
        hole_cards=hole_cards, board_cards=board_cards
    )
    trips = board_trips_rank(board_cards)
    if pair is None or trips is None:
        return False
    best_possible = 13 if trips == 14 else 14
    return pair >= best_possible


def hero_has_quads_on_trips_board(
    *,
    hole_cards: list[str],
    board_cards: list[str],
) -> bool:
    trips = board_trips_rank(board_cards)
    if trips is None:
        return False
    hole_r = [card_rank(c) for c in hole_cards]
    return trips in hole_r


def has_full_house_or_better(*, hole_cards: list[str], board_cards: list[str]) -> bool:
    return (
        hero_full_house_trips_pair(hole_cards=hole_cards, board_cards=board_cards)
        is not None
        or _hero_has_quads_or_better(hole_cards=hole_cards, board_cards=board_cards)
    )


def _five_card_full_house(combo: list[tuple[int, str]]) -> tuple[int, int] | None:
    rc = Counter(r for r, _ in combo)
    counts = sorted(rc.values(), reverse=True)
    if not (counts[0] == 3 and len(counts) > 1 and counts[1] >= 2):
        return None
    trips = max(r for r, c in rc.items() if c == 3)
    pair = max(r for r, c in rc.items() if c >= 2 and r != trips)
    return (trips, pair)


def _hero_has_quads_or_better(*, hole_cards: list[str], board_cards: list[str]) -> bool:
    cards = _all_cards(hole_cards, board_cards)
    if len(cards) < 5:
        return False
    rank_counts = Counter(r for r, _ in cards)
    counts = sorted(rank_counts.values(), reverse=True)
    return counts[0] >= 4


def hero_full_house_trips_pair(
    *,
    hole_cards: list[str],
    board_cards: list[str],
) -> tuple[int, int] | None:
    """Best full house (trips_rank, pair_rank) from hole+board, or None if quads+ or no FH."""
    cards = _all_cards(hole_cards, board_cards)
    if len(cards) < 5:
        return None
    best: tuple[int, int] | None = None
    for combo in combinations(cards, 5):
        fh = _five_card_full_house(list(combo))
        if fh is None:
            continue
        if best is None or fh > best:
            best = fh
    return best


def nut_full_house_on_double_paired_board(board_cards: list[str]) -> tuple[int, int] | None:
    """Highest possible full house on a double-paired board (any two hole cards)."""
    if not board_double_paired(board_cards):
        return None
    counts = Counter(_board_ranks(board_cards))
    paired = sorted((r for r, c in counts.items() if c >= 2), reverse=True)
    if len(paired) < 2:
        return None
    hi, lo = paired[0], paired[1]
    singletons = [r for r, c in counts.items() if c == 1]
    candidates: list[tuple[int, int]] = [(hi, lo), (lo, hi)]
    for s in singletons:
        candidates.append((hi, s))
        candidates.append((lo, s))
    return max(candidates)


def double_paired_nut_boat_bet_pct(
    *,
    hole_cards: list[str],
    board_cards: list[str],
) -> int | None:
    """33 = nut boat w/ pair from board; 75 = nut boat pairing board singleton; else None."""
    nut = nut_full_house_on_double_paired_board(board_cards)
    if nut is None:
        return None
    hero = hero_full_house_trips_pair(hole_cards=hole_cards, board_cards=board_cards)
    if hero is None or hero != nut:
        return None
    pair_rank = hero[1]
    if Counter(_board_ranks(board_cards))[pair_rank] >= 2:
        return 33
    return 75


def _board_trips_compare_key(
    trip_rank: int, hole_kicker: int, board_ranks: list[int]
) -> tuple[int, int, int]:
    kickers = sorted(
        [hole_kicker] + [r for r in board_ranks if r != trip_rank],
        reverse=True,
    )
    k1 = kickers[0] if kickers else 0
    k2 = kickers[1] if len(kickers) > 1 else 0
    return (trip_rank, k1, k2)


def hero_one_card_board_trips(
    *,
    hole_cards: list[str],
    board_cards: list[str],
) -> tuple[int, int] | None:
    """Trips from one hole card + board pair; not pocket set, boat+, or both-hole two pair."""
    if len(hole_cards) != 2 or len(board_cards) < 3:
        return None
    if has_full_house_or_better(hole_cards=hole_cards, board_cards=board_cards):
        return None
    r0, r1 = card_rank(hole_cards[0]), card_rank(hole_cards[1])
    if r0 is None or r1 is None or r0 == r1:
        return None
    board_r = _board_ranks(board_cards)
    counts = Counter(board_r)
    pair_ranks = {r for r, c in counts.items() if c >= 2}
    if not pair_ranks:
        return None
    if r0 in pair_ranks and r1 in pair_ranks:
        return None
    if r0 in pair_ranks and r1 not in pair_ranks:
        return (r0, r1)
    if r1 in pair_ranks and r0 not in pair_ranks:
        return (r1, r0)
    return None


def hero_trips_kicker_tier(
    *,
    hole_cards: list[str],
    board_cards: list[str],
) -> int | None:
    """1 = nut trips kicker on paired board; 2 = second nut; etc."""
    info = hero_one_card_board_trips(
        hole_cards=hole_cards, board_cards=board_cards
    )
    if info is None:
        return None
    trip_rank, hole_kicker = info
    board_r = _board_ranks(board_cards)
    hero_key = _board_trips_compare_key(trip_rank, hole_kicker, board_r)
    keys = sorted(
        {
            _board_trips_compare_key(trip_rank, k, board_r)
            for k in range(2, 15)
            if k != trip_rank
        },
        reverse=True,
    )
    for i, key in enumerate(keys):
        if key == hero_key:
            return i + 1
    return len(keys) + 1


def hero_weak_one_card_board_trips(
    *,
    hole_cards: list[str],
    board_cards: list[str],
) -> bool:
    """Third-nut trips kicker or worse (one hole card + board pair)."""
    tier = hero_trips_kicker_tier(
        hole_cards=hole_cards, board_cards=board_cards
    )
    return tier is not None and tier >= 3


def hero_strong_one_card_board_trips(
    *,
    hole_cards: list[str],
    board_cards: list[str],
) -> bool:
    """Nut or second-nut trips kicker (one hole card + board pair)."""
    tier = hero_trips_kicker_tier(
        hole_cards=hole_cards, board_cards=board_cards
    )
    return tier is not None and tier <= 2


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


def hero_two_card_straight(*, hole_cards: list[str], board_cards: list[str]) -> bool:
    """Straight that needs both hole cards, e.g. 89 on 67T23. Not 89 on 679T2."""
    if len(hole_cards) != 2:
        return False
    r0, r1 = card_rank(hole_cards[0]), card_rank(hole_cards[1])
    if r0 is None or r1 is None or r0 == r1:
        return False
    board_r = set(_board_ranks(board_cards))
    # A hole rank already on the board means that hole card is not needed.
    if r0 in board_r or r1 in board_r:
        return False
    all_r = {r0, r1} | board_r
    sequences: list[set[int]] = []
    for low in range(2, 11):
        sequences.append(set(range(low, low + 5)))
    sequences.append({14, 2, 3, 4, 5})
    for seq in sequences:
        if seq <= all_r and r0 in seq and r1 in seq:
            return True
    return False


_STRAIGHT_SEQUENCES: list[set[int]] = [set(range(low, low + 5)) for low in range(2, 11)]
_STRAIGHT_SEQUENCES.append({14, 2, 3, 4, 5})
_WHEEL_STRAIGHT = {14, 2, 3, 4, 5}


def _straight_high(seq: set[int]) -> int:
    return 5 if seq == _WHEEL_STRAIGHT else max(seq)


def _straight_low(seq: set[int]) -> int:
    return 14 if seq == _WHEEL_STRAIGHT else min(seq)


def _best_straight_high(ranks: set[int]) -> int | None:
    best: int | None = None
    for seq in _STRAIGHT_SEQUENCES:
        if seq <= ranks:
            high = _straight_high(seq)
            if best is None or high > best:
                best = high
    return best


def hero_one_card_straight_info(
    *, hole_cards: list[str], board_cards: list[str]
) -> tuple[int, int, set[int]] | None:
    """Best one-card straight: (high, contributing hole rank, sequence), or None."""
    if len(hole_cards) != 2 or len(board_cards) < 4:
        return None
    hole_r = {card_rank(c) for c in hole_cards if card_rank(c) is not None}
    board_r = set(_board_ranks(board_cards))
    if not hole_r:
        return None
    best: tuple[int, int, set[int]] | None = None
    for seq in _STRAIGHT_SEQUENCES:
        if not seq <= (hole_r | board_r):
            continue
        hole_only = (seq & hole_r) - board_r
        if len(hole_only) != 1:
            continue
        high = _straight_high(seq)
        contrib = next(iter(hole_only))
        if best is None or high > best[0]:
            best = (high, contrib, seq)
    return best


def hero_one_card_straight(*, hole_cards: list[str], board_cards: list[str]) -> bool:
    """Straight that needs exactly one hole card, e.g. 89 on 679T2."""
    return hero_one_card_straight_info(hole_cards=hole_cards, board_cards=board_cards) is not None


def hero_nut_straight(*, hole_cards: list[str], board_cards: list[str]) -> bool:
    """True when no higher straight is possible from the board plus two hole cards."""
    hole_r = {card_rank(c) for c in hole_cards if card_rank(c) is not None}
    board_r = set(_board_ranks(board_cards))
    hero_high = _best_straight_high(hole_r | board_r)
    if hero_high is None:
        return False
    for seq in _STRAIGHT_SEQUENCES:
        if _straight_high(seq) <= hero_high:
            continue
        needed = seq - board_r
        if len(needed) <= 2:
            return False
    return True


def hero_bottom_end_one_card_straight(
    *, hole_cards: list[str], board_cards: list[str]
) -> bool:
    """Low-end one-card straight that a higher straight can beat, e.g. 9 on TJQK."""
    info = hero_one_card_straight_info(hole_cards=hole_cards, board_cards=board_cards)
    if info is None:
        return False
    _high, contrib, seq = info
    if contrib != _straight_low(seq):
        return False
    return not hero_nut_straight(hole_cards=hole_cards, board_cards=board_cards)


def _hole_suits(hole_cards: list[str]) -> set[str]:
    return {c.strip()[-1].lower() for c in hole_cards if len(c) >= 2}


def hero_made_flush_suit(*, hole_cards: list[str], board_cards: list[str]) -> str | None:
    """Suit of hero's made flush, or None."""
    cards = _all_cards(hole_cards, board_cards)
    hole_suits = _hole_suits(hole_cards)
    by_suit: dict[str, list[int]] = {}
    for r, s in cards:
        by_suit.setdefault(s, []).append(r)
    for suit, rs in by_suit.items():
        if len(rs) >= 5 and suit in hole_suits:
            return suit
    return None


def has_made_flush(*, hole_cards: list[str], board_cards: list[str]) -> bool:
    return hero_made_flush_suit(hole_cards=hole_cards, board_cards=board_cards) is not None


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
    """Ace/king/high tier from hole cards in the flush suit — not board-only kickers."""
    flush_suit = hero_made_flush_suit(hole_cards=hole_cards, board_cards=board_cards)
    if flush_suit is None:
        return "none"
    hole_ranks: list[int] = []
    for c in hole_cards:
        if len(c) >= 2 and c.strip()[-1].lower() == flush_suit:
            r = card_rank(c)
            if r is not None:
                hole_ranks.append(r)
    if 14 in hole_ranks:
        return "ace"
    if 13 in hole_ranks:
        return "king"
    return "low"


def _suited_ranks(cards: list[str], suit: str) -> list[int]:
    out: list[int] = []
    for c in cards:
        if len(c) >= 2 and c.strip()[-1].lower() == suit:
            r = card_rank(c)
            if r is not None:
                out.append(r)
    return out


def hero_flush_nut_level(*, hole_cards: list[str], board_cards: list[str]) -> int | None:
    """1 = nuts, 2 = second nuts, using ranks still available as hole cards.

    Suited board cards are skipped (Ad on the board makes Kd the nuts).
    Requires two hole cards of the flush suit.
    """
    suit = hero_made_flush_suit(hole_cards=hole_cards, board_cards=board_cards)
    if suit is None:
        return None
    hole_ranks = _suited_ranks(hole_cards, suit)
    if len(hole_ranks) < 2:
        return None
    board_ranks = set(_suited_ranks(board_cards, suit))
    high = max(hole_ranks)
    better = sum(1 for r in range(high + 1, 15) if r not in board_ranks)
    return better + 1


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


def _rank_dummy_card(rank: int, suit: str) -> str:
    if rank == 10:
        return f"10{suit}"
    face = {11: "J", 12: "Q", 13: "K", 14: "A"}.get(rank, str(rank))
    return f"{face}{suit}"


def gutshot_completing_ranks(
    *, hole_cards: list[str], board_cards: list[str]
) -> set[int]:
    """Ranks that complete a both-hole-cards gutshot."""
    if has_made_straight(hole_cards=hole_cards, board_cards=board_cards):
        return set()
    if straight_draw_outs(hole_cards=hole_cards, board_cards=board_cards) > 0:
        return set()
    n_board = len(board_cards)
    if n_board not in (3, 4):
        return set()
    hole_r = {card_rank(c) for c in hole_cards if card_rank(c) is not None}
    if len(hole_r) != 2:
        return set()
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
    return completing_ranks


def gutshot_straight_draw_outs(
    *, hole_cards: list[str], board_cards: list[str]
) -> int:
    """Single-card straight outs (e.g. wheel gutshot); both hole cards in the run."""
    outs = 0
    for r in gutshot_completing_ranks(hole_cards=hole_cards, board_cards=board_cards):
        outs += _straight_out_cards_remaining(r, hole_cards, board_cards)
    return outs


def _board_has_other_two_card_straight(
    *, hole_cards: list[str], board_cards: list[str]
) -> bool:
    """True when some other two hole ranks make a two-card straight on this board."""
    hero_r = frozenset(card_rank(c) for c in hole_cards if card_rank(c) is not None)
    for r0, r1 in combinations(range(2, 15), 2):
        if frozenset((r0, r1)) == hero_r:
            continue
        fake = [_rank_dummy_card(r0, "s"), _rank_dummy_card(r1, "h")]
        if hero_two_card_straight(hole_cards=fake, board_cards=board_cards):
            return True
    return False


def one_card_straight_completing_ranks(
    *, hole_cards: list[str], board_cards: list[str]
) -> set[int]:
    """Outs that make a straight with only one hole card, e.g. 9 on JT8."""
    if has_made_straight(hole_cards=hole_cards, board_cards=board_cards):
        return set()
    n_board = len(board_cards)
    if n_board not in (3, 4):
        return set()
    hole_r = {card_rank(c) for c in hole_cards if card_rank(c) is not None}
    if len(hole_r) != 2:
        return set()
    board_r = set(_board_ranks(board_cards))
    completing_ranks: set[int] = set()
    for hole_rank in hole_r:
        if hole_rank in board_r:
            continue
        known = board_r | {hole_rank}
        for run in _straight_five_rank_sets():
            if hole_rank not in run:
                continue
            missing = run - known
            if len(missing) != 1:
                continue
            completing = next(iter(missing))
            if completing in hole_r:
                continue
            if _straight_out_creates_four_liner_without_nut(
                hole_cards=hole_cards,
                board_cards=board_cards,
                completing_rank=completing,
            ):
                continue
            completing_ranks.add(completing)
    return completing_ranks


def one_card_straight_draw_outs(
    *, hole_cards: list[str], board_cards: list[str]
) -> int:
    outs = 0
    for r in one_card_straight_completing_ranks(
        hole_cards=hole_cards, board_cards=board_cards
    ):
        outs += _straight_out_cards_remaining(r, hole_cards, board_cards)
    return outs


def straight_draw_out_ranks(
    *, hole_cards: list[str], board_cards: list[str]
) -> set[int]:
    """Union of two-card and one-card straight-draw completing ranks."""
    ranks = set(one_card_straight_completing_ranks(
        hole_cards=hole_cards, board_cards=board_cards
    ))
    endpoints = _oesd_endpoint_ranks(hole_cards, board_cards)
    if endpoints:
        for r in endpoints:
            if _straight_out_creates_four_liner_without_nut(
                hole_cards=hole_cards, board_cards=board_cards, completing_rank=r
            ):
                continue
            ranks.add(r)
        return ranks
    ranks |= gutshot_completing_ranks(hole_cards=hole_cards, board_cards=board_cards)
    return ranks


def one_card_draw_completes_other_two_card_straights(
    *, hole_cards: list[str], board_cards: list[str]
) -> bool:
    """One-card straight out that also completes other two-card straights."""
    if flush_draw_outs(hole_cards=hole_cards, board_cards=board_cards) > 0:
        return False
    ranks = one_card_straight_completing_ranks(
        hole_cards=hole_cards, board_cards=board_cards
    )
    if not ranks:
        return False
    for rank in ranks:
        new_board = list(board_cards) + [_rank_dummy_card(rank, "c")]
        if _board_has_other_two_card_straight(
            hole_cards=hole_cards, board_cards=new_board
        ):
            return True
    return False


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
    straight_total = 0
    for r in straight_draw_out_ranks(hole_cards=hole_cards, board_cards=board_cards):
        straight_total += _straight_out_cards_remaining(r, hole_cards, board_cards)
    if straight_total > 0 and flush_o > 0:
        return straight_total + flush_o - straight_flush_draw_overlap_outs(
            hole_cards=hole_cards, board_cards=board_cards
        )
    return straight_total + flush_o


def _flush_risk_suits(
    *, hole_cards: list[str], board_cards: list[str]
) -> set[str]:
    """Suits where a third card on board makes a flush we are not drawing to."""
    on_board = Counter(c.strip()[-1].lower() for c in board_cards if len(c) >= 2)
    in_hole = Counter(c.strip()[-1].lower() for c in hole_cards if len(c) >= 2)
    return {suit for suit, n in on_board.items() if n >= 2 and in_hole.get(suit, 0) < 2}


def speculative_clean_draw_outs(
    *, hole_cards: list[str], board_cards: list[str]
) -> int:
    """Draw outs that do not put a third of a suit on board.

    A straight out of a two-tone suit is a flush for anyone holding that suit,
    so it is not a clean out. Flush outs stay: those are the suit we hold twice.
    """
    dirty = _flush_risk_suits(hole_cards=hole_cards, board_cards=board_cards)
    total = flush_draw_outs(hole_cards=hole_cards, board_cards=board_cards)
    # A straight out in our own flush suit is already counted in total.
    flush_suit = hero_suited_suit(hole_cards) if total > 0 else None
    for rank in straight_draw_out_ranks(hole_cards=hole_cards, board_cards=board_cards):
        remaining = _straight_out_cards_remaining(rank, hole_cards, board_cards)
        for suit in dirty:
            if remaining <= 0:
                break
            remaining -= _suit_out_cards_remaining(rank, suit, hole_cards, board_cards)
        if flush_suit is not None and remaining > 0:
            remaining -= _suit_out_cards_remaining(
                rank, flush_suit, hole_cards, board_cards
            )
        total += max(0, remaining)
    return total


_RANK_FACES = ("2", "3", "4", "5", "6", "7", "8", "9", "T", "J", "Q", "K", "A")
_SUITS = ("s", "h", "d", "c")


def _known_card_keys(cards: list[str]) -> set[str]:
    keys: set[str] = set()
    for c in cards:
        s = c.strip().upper()
        if len(s) < 2:
            continue
        face = "T" if s.startswith("10") else s[0]
        suit = s[-1].lower()
        keys.add(face + suit)
    return keys


def river_boat_outs(*, hole_cards: list[str], board_cards: list[str]) -> int:
    """River cards that improve hero to a full house or better (turn decision, 1 to come)."""
    if len(board_cards) != 4:
        return 0
    if has_full_house_or_better(hole_cards=hole_cards, board_cards=board_cards):
        return 0
    known = _known_card_keys(hole_cards + board_cards)
    outs = 0
    for face in _RANK_FACES:
        for suit in _SUITS:
            key = face + suit
            if key in known:
                continue
            if face == "T":
                river = f"10{suit}"
            else:
                river = f"{face.lower()}{suit}"
            if has_full_house_or_better(
                hole_cards=hole_cards, board_cards=board_cards + [river]
            ):
                outs += 1
    return outs


def flush_draw_hit_probability(
    *, cards_to_come: int, outs: int, unseen: int | None = None
) -> float:
    """P(hit) with `outs`. One street uses 47 unseen on the flop and 46 on the turn."""
    if outs <= 0 or cards_to_come <= 0:
        return 0.0
    if cards_to_come == 1:
        deck = 46 if unseen is None else unseen
        if deck <= 0:
            return 0.0
        return outs / deck
    if cards_to_come == 2:
        miss = 1.0
        deck = 47
        for i in range(2):
            miss *= (deck - outs - i) / (deck - i)
        return 1.0 - miss
    return 0.0


def hero_two_pair_both_hole_cards(
    *, hole_cards: list[str], board_cards: list[str]
) -> bool:
    """Two pair using both distinct hole cards (not a pocket pair, not board-only)."""
    if len(hole_cards) != 2 or len(board_cards) < 3:
        return False
    r0, r1 = card_rank(hole_cards[0]), card_rank(hole_cards[1])
    if r0 is None or r1 is None or r0 == r1:
        return False
    board = set(_board_ranks(board_cards))
    return r0 in board and r1 in board


def hero_two_pair_counterfeited(
    *, hole_cards: list[str], board_cards: list[str]
) -> bool:
    """Board pair higher than hero's lower hole pair; that lower pair does not play."""
    if not hero_two_pair_both_hole_cards(
        hole_cards=hole_cards, board_cards=board_cards
    ):
        return False
    r0, r1 = card_rank(hole_cards[0]), card_rank(hole_cards[1])
    if r0 is None or r1 is None:
        return False
    hole = {r0, r1}
    low = min(r0, r1)
    counts = Counter(_board_ranks(board_cards))
    return any(rank not in hole and n >= 2 and rank > low for rank, n in counts.items())


def hero_top_two_pair(*, hole_cards: list[str], board_cards: list[str]) -> bool:
    """Both hole cards pair the two highest distinct board ranks."""
    if not hero_two_pair_both_hole_cards(
        hole_cards=hole_cards, board_cards=board_cards
    ):
        return False
    unique_board = sorted(set(_board_ranks(board_cards)), reverse=True)
    if len(unique_board) < 2:
        return False
    top, second = unique_board[0], unique_board[1]
    hole = {card_rank(hole_cards[0]), card_rank(hole_cards[1])}
    return top in hole and second in hole


def hero_top_third_two_pair(*, hole_cards: list[str], board_cards: list[str]) -> bool:
    """Both hole cards pair the highest and third-highest distinct board ranks."""
    if not hero_two_pair_both_hole_cards(
        hole_cards=hole_cards, board_cards=board_cards
    ):
        return False
    unique_board = sorted(set(_board_ranks(board_cards)), reverse=True)
    if len(unique_board) < 3:
        return False
    top, third = unique_board[0], unique_board[2]
    hole = {card_rank(hole_cards[0]), card_rank(hole_cards[1])}
    return top in hole and third in hole


def hero_top_bottom_two_pair(
    *, hole_cards: list[str], board_cards: list[str]
) -> bool:
    """Both hole cards pair highest and lowest distinct board ranks (e.g. A7 on AJ7)."""
    if not hero_two_pair_both_hole_cards(
        hole_cards=hole_cards, board_cards=board_cards
    ):
        return False
    unique_board = sorted(set(_board_ranks(board_cards)), reverse=True)
    if len(unique_board) < 2:
        return False
    high, low = unique_board[0], unique_board[-1]
    if high == low:
        return False
    hole = {card_rank(hole_cards[0]), card_rank(hole_cards[1])}
    return high in hole and low in hole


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
