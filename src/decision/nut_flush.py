"""One-card nut flush: the A of the suit, or the K when the A is on the board.

Board holds three of the suit (draw) or four (flush made) and hero holds
exactly one card of it, the highest one still out.
"""

from __future__ import annotations

from src.decision.action import Action, ActionKind
from src.decision.pair_strategy import _can_bet, _can_check, _can_raise, _facing_bet
from src.poker.board_texture import board_double_paired, board_has_paired_rank
from src.poker.hand_eval import (
    flush_draw_hit_probability,
    has_full_house_or_better,
    has_made_straight,
    has_set_on_board,
    hero_one_card_board_trips,
    hero_pair_rank,
)
from src.poker.hand_strength import card_rank
from src.strategy.pairs_ak_ranges import SPEC_DRAW_ODDS_STRICTNESS
from src.state.hand_state import HandSnapshot

RANK_CHARS = "23456789TJQKA"
NUT_FLUSH_OUTS = 9


def _suit_of(card: str) -> str | None:
    if not card or len(card) < 2:
        return None
    return card.strip()[-1].lower()


def _rank_of(card: str) -> int | None:
    return card_rank(card)


def _has_five_run(ranks: set[int]) -> bool:
    for low in range(2, 11):
        if all(x in ranks for x in range(low, low + 5)):
            return True
    return all(x in ranks for x in (14, 2, 3, 4, 5))


def nut_flush_suit(hole: list[str], board: list[str]) -> str | None:
    """Suit of hero's one-card nut flush draw/flush, or None."""
    if len(hole) != 2 or len(board) < 3:
        return None
    suits = [_suit_of(c) for c in hole]
    if None in suits or suits[0] == suits[1]:
        return None
    board_lower = {c.strip().lower() for c in board}
    hole_lower = {c.strip().lower() for c in hole}
    for card, suit in zip(hole, suits):
        on_board = sum(1 for c in board if _suit_of(c) == suit)
        if on_board not in (3, 4):
            continue
        rank = _rank_of(card)
        if rank is None:
            continue
        missing = False
        for higher in range(rank + 1, 15):
            code = (RANK_CHARS[higher - 2] + suit).lower()
            if code not in board_lower and code not in hole_lower:
                missing = True
                break
        if not missing:
            return suit
    return None


def _four_to_straight_flush(ranks: set[int]) -> bool:
    if len(ranks) < 4:
        return False
    for r in range(2, 15):
        if r in ranks:
            continue
        if _has_five_run(ranks | {r}):
            return True
    return False


def one_card_straight_flush_available(board: list[str], suit: str) -> bool:
    """Four to a straight flush on the board: an opponent holding the fifth has it."""
    ranks = {_rank_of(c) for c in board if _suit_of(c) == suit}
    ranks.discard(None)
    return _four_to_straight_flush(ranks)


def dirty_outs(board: list[str], suit: str) -> set[str]:
    """Cards that would put four to a straight flush on the board."""
    ranks = {_rank_of(c) for c in board if _suit_of(c) == suit}
    ranks.discard(None)
    visible = {c.strip().lower() for c in board}
    out: set[str] = set()
    for r in range(2, 15):
        code = (RANK_CHARS[r - 2] + suit).lower()
        if code in visible or r in ranks:
            continue
        if _four_to_straight_flush(ranks | {r}):
            out.add(code)
    return out


def _pot(snapshot: HandSnapshot) -> float:
    return snapshot.pot or snapshot.pot_raw or 0.0


def _hero_stack(snapshot: HandSnapshot) -> float:
    for seat in snapshot.seats.values():
        if seat.is_hero:
            return seat.stack or 0.0
    return 0.0


def _villain_max_street_bet(snapshot: HandSnapshot) -> float:
    best = 0.0
    for seat in snapshot.seats.values():
        if seat.is_hero or not seat.occupied or seat.folded:
            continue
        best = max(best, seat.street_bet or 0.0)
    return best


def _implied_pool(snapshot: HandSnapshot, to_call: float) -> float:
    pool = _pot(snapshot) + to_call
    partner = getattr(snapshot, "partner_anchor", None)
    live = [
        seat
        for anchor, seat in snapshot.seats.items()
        if not seat.folded and not seat.is_hero and anchor != partner
    ]
    if not live:
        return pool
    if snapshot.street == "preflop":
        return pool + sum(seat.stack or 0.0 for seat in live)
    aggressor = max(live, key=lambda seat: seat.street_bet or 0.0)
    for seat in live:
        stack = seat.stack or 0.0
        pool += stack if seat is aggressor else stack * 0.5
    return pool


def _draw_call_ok(snapshot: HandSnapshot, suit: str) -> bool:
    to_call = snapshot.to_call or 0.0
    if to_call <= 0.01:
        return True
    board = snapshot.board_cards
    n_board = len(board)
    if n_board not in (3, 4):
        return False
    outs = max(0, NUT_FLUSH_OUTS - len(dirty_outs(board, suit)))
    if outs <= 0:
        return False
    unseen = 47 if n_board == 3 else 46
    p = flush_draw_hit_probability(cards_to_come=1, outs=outs, unseen=unseen)
    if p <= 0.0:
        return False
    pool = _implied_pool(snapshot, to_call)
    need = (to_call / p) * SPEC_DRAW_ODDS_STRICTNESS
    return pool + 0.05 >= need


def _hero_has_made_hand(snapshot: HandSnapshot) -> bool:
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if hero_pair_rank(hole_cards=hole, board_cards=board) is not None:
        return True
    if has_set_on_board(hole_cards=hole, board_cards=board):
        return True
    if hero_one_card_board_trips(hole_cards=hole, board_cards=board) is not None:
        return True
    if has_made_straight(hole_cards=hole, board_cards=board):
        return True
    return has_full_house_or_better(hole_cards=hole, board_cards=board)


def _wager_levels(snapshot: HandSnapshot) -> list[float]:
    return sorted(
        {
            round(seat.street_bet or 0.0, 2)
            for seat in snapshot.seats.values()
            if seat.occupied and (seat.street_bet or 0.0) > 0.05
        }
    )


def _facing_reraise(snapshot: HandSnapshot) -> bool:
    hero_bet = snapshot.hero_street_bet or 0.0
    if hero_bet <= 0.05 or not _facing_bet(snapshot):
        return False
    return _villain_max_street_bet(snapshot) > hero_bet + 0.05


def _all_in_under_2x_pot(snapshot: HandSnapshot, pot: float) -> bool:
    to_call = snapshot.to_call or 0.0
    if pot <= 0.05 or to_call >= 2.0 * pot - 0.05:
        return False
    vmax = _villain_max_street_bet(snapshot)
    for seat in snapshot.seats.values():
        if seat.is_hero or not seat.occupied or seat.folded:
            continue
        if abs((seat.street_bet or 0.0) - vmax) <= 0.05 and (seat.stack or 0.0) <= 0.05:
            return True
    return False


def _raise_pct(snapshot: HandSnapshot, pct: int, reason: str) -> Action:
    stack = _hero_stack(snapshot)
    pot = _pot(snapshot)
    if stack > 0 and pot > 0 and pot * (pct / 100.0) >= stack:
        return Action(ActionKind.RAISE, f"{reason}_jam", raise_pot_percent=100)
    return Action(ActionKind.RAISE, reason, raise_pot_percent=pct)


def _bet_half(snapshot: HandSnapshot, reason: str) -> Action:
    if _can_bet(snapshot) or _can_raise(snapshot):
        return Action(ActionKind.BET_POT_PERCENT, reason, raise_pot_percent=50)
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"{reason}_check")
    if _facing_bet(snapshot):
        return Action(ActionKind.CALL, f"{reason}_call")
    return Action(ActionKind.FOLD, f"{reason}_fold")


def _turn_made(snapshot: HandSnapshot, sf_board: bool) -> Action:
    pot = _pot(snapshot)
    if not _facing_bet(snapshot):
        if sf_board:
            if _can_check(snapshot):
                return Action(ActionKind.CHECK, "nut_flush_turn_sf_check")
            return Action(ActionKind.FOLD, "nut_flush_turn_sf_fold")
        return _bet_half(snapshot, "nut_flush_turn_bet_half")

    if sf_board:
        to_call = snapshot.to_call or 0.0
        if to_call <= pot * 0.5 + 0.05:
            return Action(ActionKind.CALL, "nut_flush_turn_sf_call_half")
        if _all_in_under_2x_pot(snapshot, pot):
            return Action(ActionKind.CALL, "nut_flush_turn_sf_call_allin")
        return Action(ActionKind.FOLD, "nut_flush_turn_sf_fold_big")

    if _facing_reraise(snapshot):
        if len(_wager_levels(snapshot)) >= 4:
            return _raise_pct(snapshot, 100, "nut_flush_turn_reraise_100")
        return _raise_pct(snapshot, 33, "nut_flush_turn_reraise_33")

    to_call = snapshot.to_call or 0.0
    if to_call < pot * 0.5 - 0.05:
        return _raise_pct(snapshot, 33, "nut_flush_turn_raise_33")
    if to_call <= pot + 0.05:
        return Action(ActionKind.CALL, "nut_flush_turn_call_half_to_pot")
    if _all_in_under_2x_pot(snapshot, pot):
        return Action(ActionKind.CALL, "nut_flush_turn_call_overbet_allin")
    return Action(ActionKind.CALL, "nut_flush_turn_call_overbet")


def _river_made(snapshot: HandSnapshot, sf_board: bool) -> Action:
    pot = _pot(snapshot)
    board = snapshot.board_cards
    paired = board_has_paired_rank(board)

    if sf_board:
        if not _facing_bet(snapshot):
            if board_double_paired(board):
                if _can_check(snapshot):
                    return Action(ActionKind.CHECK, "nut_flush_river_sf_dp_check")
                return Action(ActionKind.FOLD, "nut_flush_river_sf_dp_fold")
            return _bet_half(snapshot, "nut_flush_river_sf_bet_half")
        if _facing_reraise(snapshot):
            hero_bet = snapshot.hero_street_bet or 0.0
            if _villain_max_street_bet(snapshot) <= 2.0 * hero_bet + 0.05:
                return Action(ActionKind.CALL, "nut_flush_river_sf_call_2x")
            return Action(ActionKind.FOLD, "nut_flush_river_sf_fold_over_2x")
        to_call = snapshot.to_call or 0.0
        if to_call <= pot * 0.5 + 0.05:
            return Action(ActionKind.CALL, "nut_flush_river_sf_call_half")
        return Action(ActionKind.FOLD, "nut_flush_river_sf_fold_big")

    if not paired:
        if not _facing_bet(snapshot):
            return _bet_half(snapshot, "nut_flush_river_bet_half")
        return _raise_pct(snapshot, 33, "nut_flush_river_raise_33")

    if not _facing_bet(snapshot):
        return _bet_half(snapshot, "nut_flush_river_paired_bet_half")
    if _facing_reraise(snapshot):
        hero_bet = snapshot.hero_street_bet or 0.0
        if _villain_max_street_bet(snapshot) > 2.0 * hero_bet + 0.05:
            return Action(ActionKind.FOLD, "nut_flush_river_paired_fold_over_2x")
        return Action(ActionKind.CALL, "nut_flush_river_paired_call_2x")
    to_call = snapshot.to_call or 0.0
    if to_call <= pot * 0.5 + 0.05:
        return _raise_pct(snapshot, 33, "nut_flush_river_paired_raise_33")
    if to_call <= pot + 0.05:
        return Action(ActionKind.CALL, "nut_flush_river_paired_call_half_to_pot")
    return Action(ActionKind.FOLD, "nut_flush_river_paired_fold_full_pot")


def decide_one_card_nut_flush(snapshot: HandSnapshot) -> Action | None:
    """One-card nut flush draw or flush. None = not this spot."""
    if snapshot.street not in ("flop", "turn", "river"):
        return None
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    suit = nut_flush_suit(hole, board)
    if suit is None:
        return None
    on_board = sum(1 for c in board if _suit_of(c) == suit)
    if on_board not in (3, 4):
        return None
    made = on_board >= 4

    if not made:
        if _hero_has_made_hand(snapshot):
            return None
        if _facing_bet(snapshot):
            if _draw_call_ok(snapshot, suit):
                return Action(ActionKind.CALL, "nut_flush_draw_call_odds")
            return Action(ActionKind.FOLD, "nut_flush_draw_fold_odds")
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, "nut_flush_draw_check")
        return None

    sf_board = one_card_straight_flush_available(board, suit)
    if snapshot.street == "turn":
        return _turn_made(snapshot, sf_board)
    return _river_made(snapshot, sf_board)
