"""22–JJ set-mine, 54s+ connectors + suited aces, QQ+/AK (premiums use simple_preflop)."""

from __future__ import annotations

from dataclasses import replace

from src.decision.action import Action, ActionKind
from src.decision.pair_strategy import _can_bet, _can_check, _can_raise, _facing_bet
from src.decision.nut_flush import decide_one_card_nut_flush
from src.decision.chart_preflop import _load_table_layout, _open_raise, is_preflop_spot
from src.decision.simple_preflop import _simple_three_bet, decide_simple_8max_preflop
from src.poker.board_texture import (
    board_double_paired,
    board_has_overcard_to_pair,
    board_has_paired_rank,
    four_flush_on_board_of_suit,
    four_to_flush,
    four_to_straight,
    four_to_straight_flush,
    board_four_contiguous_straight,
    hero_holds_four_straight_top,
)
from src.poker.hand_strength import card_rank
from src.poker.hand_eval import (
    ak_straight_on_four_flush_no_blocker,
    flush_draw_hit_probability,
    flush_draw_outs,
    has_front_door_flush_draw,
    double_paired_nut_boat_bet_pct,
    has_full_house_or_better,
    board_quads_chop_river,
    board_trips_rank,
    hero_has_quads_on_trips_board,
    trips_board_boat_invulnerable,
    trips_board_boat_tier,
    hero_weak_one_card_board_trips,
    hero_strong_one_card_board_trips,
    has_made_flush,
    has_made_straight,
    hero_two_card_straight,
    hero_one_card_straight,
    hero_nut_straight,
    hero_bottom_end_one_card_straight,
    river_boat_outs,
    speculative_combo_draw_outs,
    speculative_clean_draw_outs,
    one_card_draw_completes_other_two_card_straights,
    has_set_on_board,
    clean_set_mine_outs,
    hero_one_card_board_trips,
    hero_pocket_overpair,
    hero_flush_blocker_tier,
    hero_flush_nut_level,
    hero_made_flush_suit,
    hero_pair_rank,
    hero_suited_suit,
    hero_top_bottom_two_pair,
    hero_top_third_two_pair,
    hero_top_two_pair,
    hero_two_pair_both_hole_cards,
    hero_two_pair_counterfeited,
    pocket_pair_rank,
)
from src.poker.hole_cards import hole_cards_key
from src.poker.position_8max import (
    count_limpers,
    facing_3bet_after_hero_open,
    hero_is_big_blind_preflop,
    _hero_unacted_bb_from_posts,
    hero_position_8max_with_fallback,
    hero_street_bet_amount,
    infer_bb_size,
    preflop_facing_4bet_plus,
    preflop_open_bet_size,
    preflop_raise_tiers,
    voluntary_raise_present,
)
from src.strategy.sizing import SIMPLE_FOUR_BET_PLUS_POT_PERCENT
from src.strategy.simple_preflop_ranges import SIMPLE_HUGE_OPEN_MIN_BB
from src.poker.range_build import pairs_at_least
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot
from src.team.partner import resolve_partner_anchor
from src.strategy.pairs_ak_ranges import (
    AK_HANDS,
    AQO_HANDS,
    PLAYABLE,
    PREMIUM_PAIRS,
    SHORT_JAM_MAX_COMMIT_MULTIPLIER,
    SHORT_JAM_PREFLOP_CALL,
    SMALL_PAIR_CALL_MULTIPLIER,
    SUITED_CONNECTOR_CALL_MULTIPLIER,
    ONE_CARD_SHARED_STRAIGHT_ODDS_MULT,
    SPEC_DRAW_ODDS_STRICTNESS,
    HandBucket,
    classify_hand,
    bb_min_open_call_shape,
    sb_limped_complete_call_shape,
)


def _pot(snapshot: HandSnapshot) -> float:
    return snapshot.pot or snapshot.pot_raw or 0.0


def _hero_stack(snapshot: HandSnapshot) -> float:
    for s in snapshot.seats.values():
        if s.is_hero:
            return s.stack or 0.0
    return 0.0


def _sum_stacks_not_folded(snapshot: HandSnapshot) -> float:
    """Stack behind for every seat still in the hand (incl. players yet to act)."""
    total = 0.0
    for s in snapshot.seats.values():
        if s.folded or s.is_hero:
            continue
        total += s.stack or 0.0
    return total


def _implied_win_pool(snapshot: HandSnapshot, to_call: float) -> float:
    """What we can still win: pot, call, and the stacks that can actually pay.

    Postflop only the aggressor counts at full stack. Anyone yet to act can
    fold and anyone who already called is unlikely to add more, so both are
    halved. Preflop nobody folds for one bet, so every stack counts in full.
    A team partner's stack is excluded either way: those chips come back to us.
    """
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


def _preflop_implied_call_ok(snapshot: HandSnapshot, *, multiplier: int) -> bool:
    to_call = snapshot.to_call or 0.0
    if to_call <= 0.01:
        return True
    pool = _implied_win_pool(snapshot, to_call)
    return to_call * multiplier <= pool + 0.05


def small_pair_preflop_call_ok(snapshot: HandSnapshot) -> bool:
    return _preflop_implied_call_ok(
        snapshot, multiplier=SMALL_PAIR_CALL_MULTIPLIER
    )


def suited_connector_preflop_call_ok(snapshot: HandSnapshot) -> bool:
    return _preflop_implied_call_ok(
        snapshot, multiplier=SUITED_CONNECTOR_CALL_MULTIPLIER
    )


QQ_DEEP_STACK_BB = 100.0


def _deepest_live_stack_bb(snapshot: HandSnapshot) -> float | None:
    """Deepest live stack in big blinds, or None when the blind size is unknown."""
    if snapshot.street == "preflop":
        bb = _preflop_bb_size(snapshot)
    else:
        bb = infer_bb_size(snapshot)
    if bb is None or bb <= 0.05:
        return None
    partner = getattr(snapshot, "partner_anchor", None)
    deepest = 0.0
    for seat in snapshot.seats.values():
        if not seat.occupied or seat.folded or seat.stack is None:
            continue
        if seat.is_hero or (partner and seat.anchor == partner):
            continue
        deepest = max(deepest, float(seat.stack))
    if deepest <= 0.05:
        return None
    depth = deepest / bb
    import os

    if os.environ.get("REBET_DEBUG_QQ"):
        print(f"[qq_deep] bb={bb:.2f} deepest_opp={deepest:.2f} = {depth:.1f}bb")
    return depth


def qq_deep_stack(snapshot: HandSnapshot) -> bool:
    """Someone live is deeper than 100bb — QQ drops out of the premium tier."""
    depth = _deepest_live_stack_bb(snapshot)
    return depth is not None and depth > QQ_DEEP_STACK_BB + 0.05


def qq_plays_as_small_pair(snapshot: HandSnapshot) -> bool:
    """Hero holding QQ while the table is deeper than 100bb: set-mine with 22-JJ."""
    if hole_cards_key(snapshot.hero_hole_cards) != "QQ":
        return False
    return qq_deep_stack(snapshot)


def _spec_four_straight_board_without_top(
    hole: list[str], board: list[str]
) -> bool:
    return board_four_contiguous_straight(board) and not hero_holds_four_straight_top(
        hole, board
    )


def speculative_spec_draw_call_ok(snapshot: HandSnapshot) -> bool:
    """Flush, straight, or combo draw — one-street implied odds × 1.5."""
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if _spec_four_straight_board_without_top(hole, board):
        return False
    if speculative_combo_draw_outs(hole_cards=hole, board_cards=board) <= 0:
        return False
    # Only flush-safe outs are priced; the rest complete a flush for someone.
    outs = speculative_clean_draw_outs(hole_cards=hole, board_cards=board)
    if outs <= 0:
        return False
    n_board = len(board)
    if n_board not in (3, 4):
        return False
    to_call = snapshot.to_call or 0.0
    if to_call <= 0.01:
        return True
    # Flop calls price only the turn card; a river bet would change the odds.
    unseen = 47 if n_board == 3 else 46
    p = flush_draw_hit_probability(cards_to_come=1, outs=outs, unseen=unseen)
    if p <= 0.0:
        return False
    pool = _implied_win_pool(snapshot, to_call)
    strictness = SPEC_DRAW_ODDS_STRICTNESS
    if one_card_draw_completes_other_two_card_straights(
        hole_cards=hole, board_cards=board
    ):
        strictness *= ONE_CARD_SHARED_STRAIGHT_ODDS_MULT
    min_pool = (to_call / p) * strictness
    return pool + 0.05 >= min_pool


def speculative_flush_draw_call_ok(snapshot: HandSnapshot) -> bool:
    """Alias for combined flush / straight / combo draw implied odds."""
    return speculative_spec_draw_call_ok(snapshot)


def scary_turn_boat_call_ok(snapshot: HandSnapshot) -> bool:
    """Turn call to boat: break-even implied pool × SPEC_DRAW_ODDS_STRICTNESS (1.5)."""
    if snapshot.street != "turn":
        return False
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    outs = river_boat_outs(hole_cards=hole, board_cards=board)
    if outs <= 0:
        return False
    to_call = snapshot.to_call or 0.0
    if to_call <= 0.01:
        return True
    p = flush_draw_hit_probability(cards_to_come=1, outs=outs)
    if p <= 0.0:
        return False
    pool = _implied_win_pool(snapshot, to_call)
    min_pool = (to_call / p) * SPEC_DRAW_ODDS_STRICTNESS
    return pool + 0.05 >= min_pool


def _street_bet_total(snapshot: HandSnapshot) -> float:
    bets = [(s.street_bet or 0.0) for s in snapshot.seats.values() if s.occupied]
    return max(bets) if bets else 0.0


def _bet_lte_quarter_pot(snapshot: HandSnapshot) -> bool:
    to_call = snapshot.to_call or 0.0
    pot = _pot(snapshot)
    if pot <= 0:
        return to_call <= 0.01
    return to_call <= pot * 0.25 + 0.05


def _bet_lte_half_pot(snapshot: HandSnapshot) -> bool:
    to_call = snapshot.to_call or 0.0
    pot = _pot(snapshot)
    if pot <= 0:
        return to_call <= 0.01
    return to_call <= pot * 0.5 + 0.05


def _bet_lt_half_pot(snapshot: HandSnapshot) -> bool:
    to_call = snapshot.to_call or 0.0
    pot = _pot(snapshot)
    if pot <= 0:
        return to_call <= 0.01
    return to_call < pot * 0.5 - 0.05


def _bet_lte_third_pot(snapshot: HandSnapshot) -> bool:
    to_call = snapshot.to_call or 0.0
    pot = _pot(snapshot)
    if pot <= 0:
        return to_call <= 0.01
    return to_call <= pot / 3.0 + 0.05


def _bet_lte_33_pot(snapshot: HandSnapshot) -> bool:
    to_call = snapshot.to_call or 0.0
    pot = _pot(snapshot)
    if pot <= 0:
        return to_call <= 0.01
    return to_call <= pot * 0.33 + 0.05


def _raise_lte_multiple(snapshot: HandSnapshot, multiple: float) -> bool:
    hero_bet = snapshot.hero_street_bet or 0.0
    villain = _villain_max_street_bet(snapshot)
    if hero_bet <= 0.05:
        return False
    return villain <= hero_bet * multiple + 0.05


def _bet_lt_full_pot(snapshot: HandSnapshot) -> bool:
    to_call = snapshot.to_call or 0.0
    pot = _pot(snapshot)
    if pot <= 0:
        return to_call <= 0.01
    return to_call < pot - 0.05


def _bet_lte_full_pot(snapshot: HandSnapshot) -> bool:
    to_call = snapshot.to_call or 0.0
    pot = _pot(snapshot)
    if pot <= 0:
        return to_call <= 0.01
    return to_call <= pot + 0.05


def _bet_lte_75_pot(snapshot: HandSnapshot) -> bool:
    to_call = snapshot.to_call or 0.0
    pot = _pot(snapshot)
    if pot <= 0:
        return to_call <= 0.01
    return to_call <= pot * 0.75 + 0.05


def _bet_lte_two_thirds_pot(snapshot: HandSnapshot) -> bool:
    to_call = snapshot.to_call or 0.0
    pot = _pot(snapshot)
    if pot <= 0:
        return to_call <= 0.01
    return to_call <= pot * (2.0 / 3.0) + 0.05


def _board_three_to_flush(board: list[str]) -> bool:
    """Exactly three board cards share a suit."""
    counts: dict[str, int] = {}
    for c in board:
        if len(c) < 2:
            continue
        suit = c.strip()[-1].lower()
        counts[suit] = counts.get(suit, 0) + 1
    return max(counts.values(), default=0) == 3


def _street_wager_levels(snapshot: HandSnapshot) -> list[float]:
    levels = {
        round(s.street_bet or 0.0, 2)
        for s in snapshot.seats.values()
        if s.occupied and (s.street_bet or 0.0) > 0.05
    }
    return sorted(levels)


def _hero_has_set_or_straight_no_flush(snapshot: HandSnapshot) -> bool:
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if has_full_house_or_better(hole_cards=hole, board_cards=board):
        return False
    if has_made_flush(hole_cards=hole, board_cards=board):
        return False
    if has_set_on_board(hole_cards=hole, board_cards=board):
        return True
    return hero_two_card_straight(hole_cards=hole, board_cards=board)


def _decide_set_or_straight_three_flush(snapshot: HandSnapshot) -> Action | None:
    """Set or two-card straight on a 3-flush board: sized calls, 33% vs small bets, 2.25× vs raises."""
    if snapshot.street not in ("flop", "turn", "river"):
        return None
    if not _board_three_to_flush(snapshot.board_cards):
        return None
    if not _hero_has_set_or_straight_no_flush(snapshot):
        return None
    if not _facing_bet(snapshot):
        return None

    prefix = "set_straight_3flush"
    hero_bet = snapshot.hero_street_bet or 0.0
    if hero_bet <= 0.05:
        hero_seat = next((s for s in snapshot.seats.values() if s.is_hero), None)
        if hero_seat is not None:
            hero_bet = hero_seat.street_bet or 0.0

    # We already bet or raised: fold to a reraise; otherwise call ≤2.25× our wager.
    if hero_bet > 0.05 and _villain_max_street_bet(snapshot) > hero_bet + 0.05:
        if len(_street_wager_levels(snapshot)) >= 3:
            return Action(ActionKind.FOLD, f"{prefix}_fold_reraise")
        if _villain_max_street_bet(snapshot) <= 2.25 * hero_bet + 0.05:
            return Action(ActionKind.CALL, f"{prefix}_call_raise_225x")
        return Action(ActionKind.FOLD, f"{prefix}_fold_raise_over_225x")

    pot = _pot(snapshot)
    to_call = snapshot.to_call or 0.0
    if pot > 0.05 and to_call > pot * 0.75 + 0.05:
        return Action(ActionKind.FOLD, f"{prefix}_fold_over_75pot")
    if pot > 0.05 and to_call + 0.05 >= pot * 0.5:
        return Action(ActionKind.CALL, f"{prefix}_call_half_to_75pot")
    return _raise_or_call(snapshot, 33, f"{prefix}_raise_33")


def _board_has_flush_cards(board: list[str]) -> bool:
    counts: dict[str, int] = {}
    for c in board:
        if len(c) < 2:
            continue
        suit = c.strip()[-1].lower()
        counts[suit] = counts.get(suit, 0) + 1
    return max(counts.values(), default=0) >= 3


def _decide_river_two_card_straight_paired(
    snapshot: HandSnapshot,
) -> Action | None:
    """River two-card straight, paired board, no flush: same bet-in sizes; call raises <3× pot."""
    if snapshot.street != "river":
        return None
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if not board_has_paired_rank(board):
        return None
    if _board_has_flush_cards(board):
        return None
    if has_made_flush(hole_cards=hole, board_cards=board):
        return None
    if has_full_house_or_better(hole_cards=hole, board_cards=board):
        return None
    if not hero_two_card_straight(hole_cards=hole, board_cards=board):
        return None
    if not _facing_bet(snapshot):
        return None

    prefix = "straight_paired_river"
    if len(_street_wager_levels(snapshot)) >= 3:
        return Action(ActionKind.FOLD, f"{prefix}_fold_reraise")

    hero_bet = snapshot.hero_street_bet or 0.0
    if hero_bet <= 0.05:
        hero_seat = next((s for s in snapshot.seats.values() if s.is_hero), None)
        if hero_seat is not None:
            hero_bet = hero_seat.street_bet or 0.0

    pot = _pot(snapshot)
    to_call = snapshot.to_call or 0.0
    if hero_bet > 0.05 and _villain_max_street_bet(snapshot) > hero_bet + 0.05:
        if pot > 0.05 and to_call > pot * 3.0 + 0.05:
            return Action(ActionKind.FOLD, f"{prefix}_fold_raise_over_3pot")
        return Action(ActionKind.CALL, f"{prefix}_call_raise_lt_3pot")

    if pot > 0.05 and to_call > pot + 0.05:
        return Action(ActionKind.FOLD, f"{prefix}_fold_over_pot")
    if pot > 0.05 and to_call + 0.05 >= pot * 0.5:
        return Action(ActionKind.CALL, f"{prefix}_call_half_to_pot")
    return _raise_or_call(snapshot, 33, f"{prefix}_raise_33")


def _one_card_river_facing_three_bet(snapshot: HandSnapshot, hero_bet: float) -> bool:
    """True after we raised and now face a 3-bet."""
    if len(_street_wager_levels(snapshot)) >= 3:
        return True
    for s in snapshot.seats.values():
        if s.is_hero or not s.occupied:
            continue
        bet = s.street_bet or 0.0
        if 0.05 < bet < hero_bet - 0.05:
            return True
    return bool(
        _hero_checked_this_street(snapshot)
        and not _one_card_river_called_then_raised(snapshot, hero_bet)
    )


def _one_card_river_called_then_raised(snapshot: HandSnapshot, hero_bet: float) -> bool:
    """We matched a bet and another player raised."""
    matched = False
    raised = False
    for s in snapshot.seats.values():
        if s.is_hero or not s.occupied:
            continue
        bet = s.street_bet or 0.0
        if abs(bet - hero_bet) <= 0.05:
            matched = True
        if bet > hero_bet + 0.05:
            raised = True
    return matched and raised


def _hero_street_bet_amount_or_seat(snapshot: HandSnapshot) -> float:
    hero_bet = snapshot.hero_street_bet or 0.0
    if hero_bet <= 0.05:
        hero_seat = next((s for s in snapshot.seats.values() if s.is_hero), None)
        if hero_seat is not None:
            hero_bet = hero_seat.street_bet or 0.0
    return hero_bet


def _hero_one_card_straight_excluded(snapshot: HandSnapshot) -> bool:
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if has_full_house_or_better(hole_cards=hole, board_cards=board):
        return True
    if has_made_flush(hole_cards=hole, board_cards=board):
        return True
    if has_set_on_board(hole_cards=hole, board_cards=board):
        return True
    return hero_two_card_straight(hole_cards=hole, board_cards=board)


def _decide_one_card_straight(snapshot: HandSnapshot) -> Action | None:
    """Turn/river one-card straights. Bottom end is not treated as made."""
    if snapshot.street not in ("turn", "river"):
        return None
    if _hero_one_card_straight_excluded(snapshot):
        return None
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if not hero_one_card_straight(hole_cards=hole, board_cards=board):
        return None

    if hero_bottom_end_one_card_straight(hole_cards=hole, board_cards=board):
        if _facing_bet(snapshot):
            return Action(ActionKind.FOLD, "one_card_straight_bottom_fold")
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, "one_card_straight_bottom_check")
        return Action(ActionKind.FOLD, "one_card_straight_bottom_fold")

    if snapshot.street == "turn":
        if hero_nut_straight(hole_cards=hole, board_cards=board):
            return None
        if _facing_bet(snapshot):
            if _bet_lte_full_pot(snapshot):
                return Action(ActionKind.CALL, "one_card_straight_turn_call_pot")
            return Action(ActionKind.FOLD, "one_card_straight_turn_fold_over_pot")
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, "one_card_straight_turn_check")
        return Action(ActionKind.CHECK, "one_card_straight_turn_check")

    prefix = "one_card_straight_river"
    hero_bet = _hero_street_bet_amount_or_seat(snapshot)
    if (
        hero_bet > 0.05
        and _facing_bet(snapshot)
        and _villain_max_street_bet(snapshot) > hero_bet + 0.05
    ):
        if _one_card_river_facing_three_bet(snapshot, hero_bet):
            return Action(ActionKind.FOLD, f"{prefix}_fold_3bet")
        if _one_card_river_called_then_raised(snapshot, hero_bet):
            if _board_has_flush_cards(board):
                return Action(ActionKind.FOLD, f"{prefix}_fold_raise_after_call_flush")
            if not hero_nut_straight(hole_cards=hole, board_cards=board):
                return Action(ActionKind.FOLD, f"{prefix}_fold_raise_after_call")
            return Action(ActionKind.CALL, f"{prefix}_call_raise_after_call_nuts")
        if _villain_max_street_bet(snapshot) <= 3.0 * hero_bet + 0.05:
            return Action(ActionKind.CALL, f"{prefix}_call_raise_3x")
        return Action(ActionKind.FOLD, f"{prefix}_fold_raise_over_3x")

    if _facing_bet(snapshot):
        # Flush possible on the river: never raise; call only up to 2/3 pot.
        if _board_has_flush_cards(board):
            if _bet_lte_two_thirds_pot(snapshot):
                return Action(ActionKind.CALL, f"{prefix}_call_flush_two_thirds")
            return Action(ActionKind.FOLD, f"{prefix}_fold_flush_over_two_thirds")
        pot = _pot(snapshot)
        to_call = snapshot.to_call or 0.0
        if pot > 0.05 and to_call > pot + 0.05:
            return Action(ActionKind.FOLD, f"{prefix}_fold_over_pot")
        if pot > 0.05 and to_call + 0.05 >= pot * 0.5:
            return Action(ActionKind.CALL, f"{prefix}_call_half_to_pot")
        return _raise_or_call(snapshot, 33, f"{prefix}_raise_33")

    return _bet_or_check(snapshot, 50, f"{prefix}_bet_half")


def _hero_flush_draw_high_rank(snapshot: HandSnapshot) -> int | None:
    """Highest hole-card rank in a live flush draw; None if no flush draw."""
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if flush_draw_outs(hole_cards=hole, board_cards=board) <= 0:
        return None
    suit = hero_suited_suit(hole)
    if suit is None:
        return None
    ranks = [
        card_rank(c)
        for c in hole
        if len(c) >= 2 and c.strip()[-1].lower() == suit and card_rank(c) is not None
    ]
    if not ranks:
        return None
    return max(ranks)


def _players_still_in(snapshot: HandSnapshot) -> int:
    return sum(1 for s in snapshot.seats.values() if s.occupied and not s.folded)


def _bet_and_call_in_front(snapshot: HandSnapshot) -> bool:
    """At least two live villains have matched the current street wager."""
    vmax = _villain_max_street_bet(snapshot)
    if vmax <= 0.05:
        return False
    n = 0
    for s in snapshot.seats.values():
        if s.is_hero or not s.occupied or s.folded:
            continue
        if abs((s.street_bet or 0.0) - vmax) <= 0.05:
            n += 1
    return n >= 2


def _hero_has_pair_or_better(snapshot: HandSnapshot) -> bool:
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if hero_pair_rank(hole_cards=hole, board_cards=board) is not None:
        return True
    if has_made_straight(hole_cards=hole, board_cards=board):
        return True
    if has_made_flush(hole_cards=hole, board_cards=board):
        return True
    return False


def _decide_turn_multiway_flush_draw(snapshot: HandSnapshot) -> Action | None:
    """Turn multiway, bet+call in front: Q-high+ flush draws need implied odds; worse folds."""
    if snapshot.street != "turn" and snapshot.board_card_count != 4:
        return None
    if snapshot.street != "turn":
        return None
    if not _facing_bet(snapshot):
        return None
    if _players_still_in(snapshot) < 3:
        return None
    if not _bet_and_call_in_front(snapshot):
        return None
    if _hero_has_pair_or_better(snapshot):
        return None
    high = _hero_flush_draw_high_rank(snapshot)
    if high is None:
        return None
    if high < 12:
        return Action(ActionKind.FOLD, "turn_mw_fd_fold_below_q")
    if speculative_spec_draw_call_ok(snapshot):
        return Action(ActionKind.CALL, "turn_mw_fd_call_qplus_odds")
    return Action(ActionKind.FOLD, "turn_mw_fd_fold_qplus_odds")


def _street_has_bet_then_raise(snapshot: HandSnapshot) -> bool:
    """Two+ distinct street wager levels (open bet then raise, incl. after hero called)."""
    levels = sorted(
        {
            s.street_bet or 0.0
            for s in snapshot.seats.values()
            if s.occupied
            and not s.folded
            and (s.street_bet or 0.0) > 0.05
        }
    )
    return len(levels) >= 2 and levels[-1] > levels[0] + 0.05


def _hero_committing_call(snapshot: HandSnapshot) -> bool:
    to_call = snapshot.to_call or 0.0
    stack = _hero_stack(snapshot)
    return to_call >= stack - 0.05


def _villain_max_street_bet(snapshot: HandSnapshot) -> float:
    m = 0.0
    for s in snapshot.seats.values():
        if s.is_hero or not s.occupied or s.folded:
            continue
        m = max(m, s.street_bet or 0.0)
    return m


def _facing_villain_raise_over_hero(snapshot: HandSnapshot) -> bool:
    """Villain's street wager exceeds hero's (re-raise / check-raise)."""
    hb = snapshot.hero_street_bet or 0.0
    if not _facing_bet(snapshot):
        return False
    return hb > 0.05 and _villain_max_street_bet(snapshot) > hb + 0.05


def _facing_a_raise(snapshot: HandSnapshot) -> bool:
    """Facing a raise: we were raised, or the street already has a bet then a raise."""
    if not _facing_bet(snapshot):
        return False
    if _facing_villain_raise_over_hero(snapshot):
        return True
    return _street_has_bet_then_raise(snapshot)


def _raiser_stack_behind(snapshot: HandSnapshot) -> float | None:
    """Remaining stack of the player with the largest street wager."""
    vmax = _villain_max_street_bet(snapshot)
    if vmax <= 0.05:
        return None
    stacks: list[float] = []
    for s in snapshot.seats.values():
        if s.is_hero or not s.occupied or s.folded:
            continue
        if (s.street_bet or 0.0) + 0.05 < vmax:
            continue
        if s.stack is not None:
            stacks.append(float(s.stack))
    if not stacks:
        return None
    return max(stacks)


def _ak_one_pair_only(snapshot: HandSnapshot) -> bool:
    """AK with one pair; two pair, trips, and better keep their own lines."""
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if hole_cards_key(hole) not in AK_HANDS:
        return False
    if not _ak_has_playable_pair(snapshot):
        return False
    if hero_two_pair_both_hole_cards(hole_cards=hole, board_cards=board):
        return False
    if hero_one_card_board_trips(hole_cards=hole, board_cards=board) is not None:
        return False
    if has_full_house_or_better(hole_cards=hole, board_cards=board):
        return False
    if has_made_straight(hole_cards=hole, board_cards=board):
        return False
    if has_made_flush(hole_cards=hole, board_cards=board):
        return False
    return True


def _premium_overpair_only(snapshot: HandSnapshot) -> bool:
    """QQ+ overpair on an unpaired board; sets and two pair stay on other lines."""
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if not hero_pocket_overpair(hole_cards=hole, board_cards=board):
        return False
    if board_has_paired_rank(board):
        return False
    if has_full_house_or_better(hole_cards=hole, board_cards=board):
        return False
    return True


def _pair_overpair_facing_raise(
    snapshot: HandSnapshot, *, prefix: str
) -> Action | None:
    """Flop: fold raise if raiser has >1 pot behind. Turn: fold if >0.75 pot. Else raise."""
    if snapshot.street not in ("flop", "turn"):
        return None
    if not _facing_a_raise(snapshot):
        return None
    pot = _pot(snapshot)
    behind = _raiser_stack_behind(snapshot)
    if pot <= 0.05 or behind is None:
        return None
    if snapshot.street == "flop":
        if behind > pot + 0.05:
            return Action(ActionKind.FOLD, f"{prefix}_fold_raise_flop_deep")
        return _raise_or_call(snapshot, 75, f"{prefix}_raise_vs_raise_flop")
    if behind > pot * 0.75 + 0.05:
        return Action(ActionKind.FOLD, f"{prefix}_fold_raise_turn_deep")
    return _raise_or_call(snapshot, 75, f"{prefix}_raise_vs_raise_turn")


def _hero_last_to_act(snapshot: HandSnapshot) -> bool:
    return _opponent_checked_to_hero(snapshot)


def _four_flush_hero_suit(hole: list[str], board: list[str]) -> bool:
    """Hero holds at least one card of the suit that is four-flush on the board."""
    for c in hole:
        if len(c) < 2:
            continue
        suit = c.strip()[-1].lower()
        if four_flush_on_board_of_suit(board, suit):
            return True
    return False


def _spec_call_all_in(snapshot: HandSnapshot, reason: str) -> Action:
    return Action(ActionKind.CALL, reason)


def _trivial_raise_over_hero_bet(snapshot: HandSnapshot) -> bool:
    """Villain re-raise/shove is only slightly above hero's wager (e.g. bet 10, jam 11)."""
    hb = snapshot.hero_street_bet or 0.0
    if hb <= 0.05:
        return False
    vmax = _villain_max_street_bet(snapshot)
    return vmax <= 1.25 * hb + 0.05


def _spec_k_small_raise_over_hero_bet(snapshot: HandSnapshot) -> bool:
    return _trivial_raise_over_hero_bet(snapshot)


def _call_if_trivial_reraise_over_hero_bet(
    snapshot: HandSnapshot, *, prefix: str
) -> Action | None:
    if _facing_bet(snapshot) and _trivial_raise_over_hero_bet(snapshot):
        return _spec_call_all_in(snapshot, f"{prefix}_call_trivial_raise")
    return None


def _spec_k_facing_raise_over_hero(snapshot: HandSnapshot, *, prefix: str) -> Action:
    if _spec_k_small_raise_over_hero_bet(snapshot):
        return _spec_call_all_in(snapshot, f"{prefix}_call_small_raise")
    return Action(ActionKind.FOLD, f"{prefix}_fold_raise")


def _spec_two_card_unpaired_3flush(hole: list[str], board: list[str]) -> bool:
    if board_has_paired_rank(board) or four_to_flush(board):
        return False
    suit = hero_made_flush_suit(hole_cards=hole, board_cards=board)
    if suit is None:
        return False
    hole_n = sum(1 for c in hole if len(c) >= 2 and c.strip()[-1].lower() == suit)
    board_n = sum(1 for c in board if len(c) >= 2 and c.strip()[-1].lower() == suit)
    return hole_n >= 2 and board_n == 3


def _spec_flush_facing_raise_over_bet(
    snapshot: HandSnapshot, hole: list[str], board: list[str]
) -> Action | None:
    """Two-card flush, unpaired 3-flush: nuts/2nd nuts 3-bet 75%; worse call unless >3x."""
    if not _facing_villain_raise_over_hero(snapshot):
        return None
    if not _spec_two_card_unpaired_3flush(hole, board):
        return None
    level = hero_flush_nut_level(hole_cards=hole, board_cards=board)
    if level is None:
        return None
    if level <= 2:
        return _raise_or_call(snapshot, 75, "spec_flush_xr_75")
    hb = snapshot.hero_street_bet or 0.0
    vmax = _villain_max_street_bet(snapshot)
    if hb > 0.05 and vmax > 3.0 * hb + 0.05:
        return Action(ActionKind.FOLD, "spec_flush_fold_raise_over_3x")
    return Action(ActionKind.CALL, "spec_flush_call_raise")


def _spec_k_facing_bet(snapshot: HandSnapshot, *, prefix: str) -> Action:
    """K-high in our hand (not board) on 4-flush: small raises; shove call only if ≤⅓ pot."""
    if _facing_villain_raise_over_hero(snapshot):
        return _spec_k_facing_raise_over_hero(snapshot, prefix=prefix)
    if _hero_committing_call(snapshot):
        if _bet_lte_third_pot(snapshot):
            return _spec_call_all_in(snapshot, f"{prefix}_call_small_shove")
        return Action(ActionKind.FOLD, f"{prefix}_fold_shove")
    if _bet_lte_half_pot(snapshot):
        return _spec_call_all_in(snapshot, f"{prefix}_call_half")
    return Action(ActionKind.FOLD, f"{prefix}_fold_big")


def _spec_ace_reraise_or_call_shove(
    snapshot: HandSnapshot,
    *,
    prefix: str,
) -> Action:
    if _hero_committing_call(snapshot) and not _can_raise(snapshot):
        return _spec_call_all_in(snapshot, f"{prefix}_call_shove")
    return _raise_or_call(snapshot, 33, f"{prefix}_raise_33")


def _spec_sf_river_ace_facing_reraise(snapshot: HandSnapshot) -> Action | None:
    """After our river lead: call if raise <1.5× our bet; else fold (all-in call)."""
    hb = snapshot.hero_street_bet or 0.0
    if hb <= 0.05 or not _facing_bet(snapshot):
        return None
    raise_size = _villain_max_street_bet(snapshot) - hb
    if raise_size >= 1.5 * hb - 0.05:
        if _hero_committing_call(snapshot):
            return _spec_call_all_in(snapshot, "spec_sf_ace_rr_call_shove")
        return Action(ActionKind.FOLD, "spec_sf_ace_rr_fold_big")
    return _spec_call_all_in(snapshot, "spec_sf_ace_rr_call_small")


def _anyone_bet_this_street(snapshot: HandSnapshot) -> bool:
    return _street_bet_total(snapshot) > 0.05


def _opponent_checked_to_hero(snapshot: HandSnapshot) -> bool:
    if snapshot.opponent_checked:
        return True
    for s in snapshot.seats.values():
        if not s.is_hero and s.occupied and not s.folded and s.checked:
            return True
    return False


def _raise_pct(pct: int, reason: str) -> Action:
    return Action(ActionKind.RAISE, reason, raise_pot_percent=pct)


def _bet_pct(pct: int, reason: str) -> Action:
    return Action(ActionKind.BET_POT_PERCENT, reason, raise_pot_percent=pct)


def _raise_or_call(snapshot: HandSnapshot, pct: int, reason: str) -> Action:
    """Re-raise at pct; if no RAISE button, call / bet / check — never auto-fold a set line."""
    if _can_raise(snapshot):
        return _raise_pct(pct, reason)
    if _facing_bet(snapshot):
        return Action(ActionKind.CALL, f"{reason}_call")
    if _can_bet(snapshot):
        return _bet_pct(pct, f"{reason}_bet")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"{reason}_check")
    return Action(ActionKind.FOLD, f"{reason}_fold_no_raise")


def _bet_or_check(snapshot: HandSnapshot, pct: int, reason: str) -> Action:
    if _can_bet(snapshot) or _can_raise(snapshot):
        return _bet_pct(pct, reason)
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"{reason}_check_no_bet")
    if _facing_bet(snapshot):
        return Action(ActionKind.CALL, f"{reason}_call")
    return Action(ActionKind.FOLD, f"{reason}_fold")


def _checkdown_action(
    snapshot: HandSnapshot,
    *,
    prefix: str,
    turn_set_boat_odds: bool = False,
) -> Action:
    facing = _facing_bet(snapshot)
    if facing:
        if turn_set_boat_odds and scary_turn_boat_call_ok(snapshot):
            return Action(ActionKind.CALL, f"{prefix}_call_boat_odds")
        if _bet_lte_quarter_pot(snapshot):
            return Action(ActionKind.CALL, f"{prefix}_call_quarter")
        return Action(ActionKind.FOLD, f"{prefix}_fold_scary")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"{prefix}_check")
    return Action(ActionKind.FOLD, f"{prefix}_fold")


def _scary_board_no_boat(
    snapshot: HandSnapshot,
    *,
    pair_rank: int | None = None,
    check_straight_flush: bool = True,
    check_overcard: bool = False,
) -> bool:
    board = snapshot.board_cards
    if has_full_house_or_better(
        hole_cards=snapshot.hero_hole_cards,
        board_cards=board,
    ):
        return False
    if not (four_to_straight(board) or four_to_flush(board)):
        return False
    if check_straight_flush:
        if has_made_straight(hole_cards=snapshot.hero_hole_cards, board_cards=board):
            return False
        if has_made_flush(hole_cards=snapshot.hero_hole_cards, board_cards=board):
            return False
    if check_overcard and pair_rank is not None:
        if board_has_overcard_to_pair(board, pair_rank):
            return True
    return True


def _premium_scary_board(snapshot: HandSnapshot, pair_rank: int) -> bool:
    board = snapshot.board_cards
    if has_full_house_or_better(
        hole_cards=snapshot.hero_hole_cards,
        board_cards=board,
    ):
        return False
    if board_has_overcard_to_pair(board, pair_rank):
        return True
    if not (four_to_straight(board) or four_to_flush(board)):
        return False
    hole = snapshot.hero_hole_cards
    made = has_made_straight(hole_cards=hole, board_cards=board) or has_made_flush(
        hole_cards=hole, board_cards=board
    )
    return not made


def _value_line_action(
    snapshot: HandSnapshot,
    *,
    prefix: str,
    turn_bet_pct: int = 75,
) -> Action:
    """75% pot (or jam) until stacked."""
    facing = _facing_bet(snapshot)
    pot = _pot(snapshot)
    stack = _hero_stack(snapshot)
    street = snapshot.street

    if facing:
        return _raise_or_call(snapshot, turn_bet_pct, f"{prefix}_raise_value")

    if street in ("turn", "river") and stack > 0 and pot > 0 and stack <= pot + 0.05:
        return _raise_or_call(snapshot, 100, f"{prefix}_jam_short")

    if _can_check(snapshot):
        return _bet_or_check(snapshot, turn_bet_pct, f"{prefix}_bet_value")

    if facing:
        return Action(ActionKind.CALL, f"{prefix}_call_value")
    return Action(ActionKind.FOLD, f"{prefix}_fold")


def _two_pair_checked_through_bet_pct(snapshot: HandSnapshot) -> int | None:
    """Lead size after a street checks through, or after we already bet the turn 75%."""
    board = snapshot.board_cards
    if four_to_flush(board) or four_to_straight(board):
        return None
    if board_has_paired_rank(board):
        return None
    if snapshot.street == "turn" and snapshot.premium_top_set_flop_line == "check_check":
        return 75
    if snapshot.street != "river":
        return None
    if snapshot.turn_street_check_through:
        return 75
    if (
        snapshot.premium_top_set_flop_line == "check_check"
        and snapshot.hero_turn_wager_line == "bet_called"
    ):
        return 50
    return None


def _two_pair_river_raise_call_multiple(snapshot: HandSnapshot) -> float:
    """Strong unpaired two pair calls ≤2.5×; weak or paired boards call ≤2.25×."""
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    strong = hero_top_two_pair(
        hole_cards=hole, board_cards=board
    ) or hero_top_bottom_two_pair(hole_cards=hole, board_cards=board)
    if strong and not board_has_paired_rank(board):
        return 2.5
    return 2.25


def _two_pair_checked_through_line(snapshot: HandSnapshot) -> Action | None:
    """Non-scare two pair: lead after check-through; fold to a raise of our bet."""
    pct = _two_pair_checked_through_bet_pct(snapshot)
    if pct is None:
        return None
    prefix = "two_pair_delay"
    if _facing_villain_raise_over_hero(snapshot):
        if snapshot.street == "river" and _raise_lte_multiple(
            snapshot, _two_pair_river_raise_call_multiple(snapshot)
        ):
            return None
        return Action(ActionKind.FOLD, f"{prefix}_fold_raise")
    if _facing_bet(snapshot):
        if (
            snapshot.street == "river"
            and snapshot.turn_street_check_through
            and (snapshot.hero_street_bet or 0.0) <= 0.05
            and not _bet_lt_half_pot(snapshot)
        ):
            if _bet_lte_75_pot(snapshot):
                return Action(ActionKind.CALL, f"{prefix}_call_vs_bet_75")
            return Action(ActionKind.FOLD, f"{prefix}_fold_vs_bet_over_75")
        return None
    if _can_bet(snapshot) or _opponent_checked_to_hero(snapshot):
        return _bet_or_check(
            snapshot, pct, f"{prefix}_{snapshot.street}_bet_{pct}"
        )
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"{prefix}_check")
    return None


def _hero_weak_trips_delay_hand(snapshot: HandSnapshot) -> bool:
    """Third-kicker or worse one-card trips; nut/second-nut keep their own line."""
    return hero_weak_one_card_board_trips(
        hole_cards=snapshot.hero_hole_cards,
        board_cards=snapshot.board_cards,
    )


def _trips_checked_through_bet_pct(snapshot: HandSnapshot) -> int | None:
    """Lead size after a street checks through, or after we already bet the turn 75%."""
    board = snapshot.board_cards
    if four_to_flush(board) or four_to_straight(board):
        return None
    if snapshot.street == "turn" and snapshot.premium_top_set_flop_line == "check_check":
        return 75
    if snapshot.street != "river":
        return None
    if snapshot.turn_street_check_through:
        return 75
    if (
        snapshot.premium_top_set_flop_line == "check_check"
        and snapshot.hero_turn_wager_line == "bet_called"
    ):
        return 50
    return None


def _trips_checked_through_line(snapshot: HandSnapshot) -> Action | None:
    """Third-kicker trips: lead after a street checks through; fold to a raise."""
    if not _hero_weak_trips_delay_hand(snapshot):
        return None
    pct = _trips_checked_through_bet_pct(snapshot)
    if pct is None:
        return None
    prefix = "trips_delay"
    if _facing_villain_raise_over_hero(snapshot):
        return Action(ActionKind.FOLD, f"{prefix}_fold_raise")
    if _facing_bet(snapshot):
        return None
    if _can_bet(snapshot) or _opponent_checked_to_hero(snapshot):
        return _bet_or_check(
            snapshot, pct, f"{prefix}_{snapshot.street}_bet_{pct}"
        )
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"{prefix}_check")
    return None


def _two_pair_turn_reraise_action(snapshot: HandSnapshot) -> Action:
    """Turn reraise: jam <½ pot behind; ½–1 pot raise 100% top two/third else fold; >pot fold."""
    pot = _pot(snapshot)
    behind = _raiser_stack_behind(snapshot)
    if pot <= 0.05 or behind is None:
        return Action(ActionKind.FOLD, "two_pair_turn_fold_reraise")
    if behind < pot * 0.5 - 0.05:
        return _raise_or_call(snapshot, 100, "two_pair_turn_jam_reraise_short")
    if behind > pot + 0.05:
        return Action(ActionKind.FOLD, "two_pair_turn_fold_reraise_deep")
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    strong = hero_top_two_pair(
        hole_cards=hole, board_cards=board
    ) or hero_top_third_two_pair(hole_cards=hole, board_cards=board)
    if strong:
        return _raise_or_call(snapshot, 100, "two_pair_turn_raise_100_reraise")
    return Action(ActionKind.FOLD, "two_pair_turn_fold_reraise_weak")


def _two_pair_turn_flush_miss_line(snapshot: HandSnapshot) -> Action | None:
    """Turn, flush missed, 3-way or fewer: barrel 75%; reraises use stack-behind bands."""
    if snapshot.street != "turn":
        return None
    if _board_has_flush_cards(snapshot.board_cards):
        return None
    if _players_still_in(snapshot) > 3:
        return None
    if _facing_a_raise(snapshot):
        return _two_pair_turn_reraise_action(snapshot)
    if _facing_bet(snapshot):
        return None
    if _can_bet(snapshot) or _opponent_checked_to_hero(snapshot):
        return _bet_or_check(snapshot, 75, "two_pair_turn_bet_75")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, "two_pair_turn_check")
    return None


def _two_pair_facing_bet_line(snapshot: HandSnapshot) -> Action | None:
    """Turn: call a bet. River: raise 33% vs <½ pot; call 3-bet ≤2.5×, else fold."""
    board = snapshot.board_cards
    if four_to_flush(board) or four_to_straight(board):
        return None
    if snapshot.street not in ("turn", "river"):
        return None
    if not _facing_bet(snapshot):
        return None
    if _facing_villain_raise_over_hero(snapshot):
        if snapshot.street == "river" and _raise_lte_multiple(
            snapshot, _two_pair_river_raise_call_multiple(snapshot)
        ):
            mult = _two_pair_river_raise_call_multiple(snapshot)
            reason = (
                "two_pair_river_call_3bet_25x"
                if mult >= 2.5 - 0.01
                else "two_pair_river_call_raise_225x"
            )
            return Action(ActionKind.CALL, reason)
        return Action(ActionKind.FOLD, "two_pair_fold_3bet")
    if snapshot.street == "turn":
        return Action(ActionKind.CALL, "two_pair_turn_call")
    if _bet_lt_half_pot(snapshot):
        return _raise_or_call(snapshot, 33, "two_pair_river_raise_33")
    return None


def _two_pair_passive_line(snapshot: HandSnapshot) -> Action:
    """Check/call ≤half pot; river after a check calls ≤75% on unpaired boards."""
    prefix = "two_pair"
    if _facing_villain_raise_over_hero(snapshot):
        if snapshot.street == "river" and _raise_lte_multiple(snapshot, 2.25):
            return Action(ActionKind.CALL, f"{prefix}_river_call_raise_225x")
        trivial = _call_if_trivial_reraise_over_hero_bet(snapshot, prefix=prefix)
        if trivial is not None:
            return trivial
        return Action(ActionKind.FOLD, f"{prefix}_fold_reraise")
    if _facing_bet(snapshot):
        hero_lead = snapshot.hero_street_bet or 0.0
        if snapshot.street == "river" and hero_lead > 0.05:
            return Action(ActionKind.FOLD, f"{prefix}_river_fold_vs_xr")
        if (
            snapshot.street == "river"
            and hero_lead <= 0.05
            and not board_has_paired_rank(snapshot.board_cards)
        ):
            if _bet_lte_75_pot(snapshot):
                return Action(ActionKind.CALL, f"{prefix}_river_check_call_75")
            return Action(ActionKind.FOLD, f"{prefix}_river_check_fold_over_75")
        if _bet_lte_half_pot(snapshot):
            return Action(ActionKind.CALL, f"{prefix}_call_half")
        return Action(ActionKind.FOLD, f"{prefix}_fold_over_half")
    if snapshot.street == "river" and _hero_last_to_act(snapshot):
        return _bet_or_check(snapshot, 50, f"{prefix}_river_half")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"{prefix}_check")
    return Action(ActionKind.FOLD, f"{prefix}_fold")


def _decide_weak_board_trips(snapshot: HandSnapshot) -> Action | None:
    """Third-nut (or worse) one-card board trips: call-only; fold to reraises / overbet."""
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if not hero_weak_one_card_board_trips(hole_cards=hole, board_cards=board):
        return None
    if _facing_bet(snapshot):
        if _street_has_bet_then_raise(snapshot):
            return Action(ActionKind.FOLD, "weak_trips_fold_reraise")
        if snapshot.street == "flop":
            if _bet_lte_full_pot(snapshot):
                return Action(ActionKind.CALL, "weak_trips_flop_call")
            return Action(ActionKind.FOLD, "weak_trips_flop_overbet")
        if _bet_lte_75_pot(snapshot):
            return Action(ActionKind.CALL, "weak_trips_call")
        return Action(ActionKind.FOLD, "weak_trips_overbet")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, "weak_trips_check")
    if _facing_bet(snapshot):
        return Action(ActionKind.FOLD, "weak_trips_fold")
    return Action(ActionKind.CHECK, "weak_trips_check_heuristic")


def _decide_strong_board_trips(snapshot: HandSnapshot) -> Action | None:
    """Nut / second-nut one-card board trips — value-raise vs bets, half-pot leads."""
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if not hero_strong_one_card_board_trips(hole_cards=hole, board_cards=board):
        return None
    if _facing_villain_raise_over_hero(snapshot):
        return _raise_or_call(snapshot, 100, "strong_trips_xr")
    if _facing_bet(snapshot):
        return _raise_or_call(snapshot, 50, "strong_trips_raise_vs_bet")
    if _can_bet(snapshot) or _opponent_checked_to_hero(snapshot):
        return _bet_or_check(snapshot, 50, "strong_trips_lead_half")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, "strong_trips_check")
    return Action(ActionKind.FOLD, "strong_trips_fold")


def _never_fold_action(snapshot: HandSnapshot, pct: int, reason: str) -> Action:
    if _facing_bet(snapshot):
        return _raise_or_call(snapshot, pct, reason)
    if _can_bet(snapshot) or _opponent_checked_to_hero(snapshot):
        return _bet_or_check(snapshot, pct, reason)
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"{reason}_check")
    return Action(ActionKind.CALL, f"{reason}_call")


def _decide_board_quads_chop(snapshot: HandSnapshot) -> Action | None:
    """River board is the nuts for everyone: bet/raise pot, never fold."""
    if snapshot.street != "river":
        return None
    if not board_quads_chop_river(snapshot.board_cards):
        return None
    return _never_fold_action(snapshot, 100, "board_quads_chop")


def _trips_call_or_fold(
    snapshot: HandSnapshot, *, call_ok: bool, call_reason: str, fold_reason: str
) -> Action:
    if call_ok:
        return Action(ActionKind.CALL, call_reason)
    return Action(ActionKind.FOLD, fold_reason)


def _decide_turn_trips_boat(snapshot: HandSnapshot, *, invulnerable: bool) -> Action:
    if _facing_villain_raise_over_hero(snapshot):
        if invulnerable and _raise_lte_multiple(snapshot, 3.0):
            return Action(ActionKind.CALL, "trips_top_boat_turn_call_raise_3x")
        return Action(ActionKind.FOLD, "trips_boat_turn_fold_raise")
    if _facing_bet(snapshot):
        return _trips_call_or_fold(
            snapshot,
            call_ok=_bet_lte_full_pot(snapshot),
            call_reason="trips_boat_turn_call_pot",
            fold_reason="trips_boat_turn_fold_overbet",
        )
    if _can_bet(snapshot) or _opponent_checked_to_hero(snapshot) or _can_check(snapshot):
        if _can_bet(snapshot) or _opponent_checked_to_hero(snapshot):
            return _bet_or_check(snapshot, 50, "trips_boat_turn_bet_half")
        return Action(ActionKind.CHECK, "trips_boat_turn_check")
    return Action(ActionKind.CHECK, "trips_boat_turn_check_heuristic")


def _decide_river_second_boat(snapshot: HandSnapshot, *, rivered: bool) -> Action:
    if _facing_villain_raise_over_hero(snapshot) or _street_has_bet_then_raise(snapshot):
        return Action(ActionKind.FOLD, "trips_second_boat_fold_raise")
    if _facing_bet(snapshot):
        if rivered:
            return _trips_call_or_fold(
                snapshot,
                call_ok=_bet_lte_half_pot(snapshot),
                call_reason="trips_second_boat_rivered_call_half",
                fold_reason="trips_second_boat_rivered_fold_big",
            )
        return _trips_call_or_fold(
            snapshot,
            call_ok=_bet_lte_33_pot(snapshot),
            call_reason="trips_second_boat_call_33",
            fold_reason="trips_second_boat_fold_big",
        )
    if rivered:
        if _can_bet(snapshot) or _opponent_checked_to_hero(snapshot):
            return _bet_or_check(snapshot, 50, "trips_second_boat_rivered_bet_half")
        return Action(ActionKind.CHECK, "trips_second_boat_rivered_check")
    if _hero_last_to_act(snapshot) and (
        _can_bet(snapshot) or _opponent_checked_to_hero(snapshot)
    ):
        return _bet_or_check(snapshot, 33, "trips_second_boat_last_bet_33")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, "trips_second_boat_check")
    return Action(ActionKind.CHECK, "trips_second_boat_check_heuristic")


def _decide_river_top_boat(snapshot: HandSnapshot) -> Action:
    line = snapshot.hero_turn_wager_line
    if _facing_villain_raise_over_hero(snapshot):
        if line == "bet_called" and _raise_lte_multiple(snapshot, 3.5):
            return Action(ActionKind.CALL, "trips_top_boat_river_call_raise_35x")
        if line == "bet_raised_called" and _bet_lte_full_pot(snapshot):
            return Action(ActionKind.CALL, "trips_top_boat_river_call_after_turn_xr")
        if _bet_lte_full_pot(snapshot) and line in (None, "called", "check"):
            return Action(ActionKind.CALL, "trips_top_boat_river_call_raise_pot")
        return Action(ActionKind.FOLD, "trips_top_boat_river_fold_raise")
    if _facing_bet(snapshot):
        return _trips_call_or_fold(
            snapshot,
            call_ok=_bet_lte_full_pot(snapshot),
            call_reason="trips_top_boat_river_call_pot",
            fold_reason="trips_top_boat_river_fold_overbet",
        )
    if line == "bet_called" or line is None or snapshot.turn_street_check_through:
        if _can_bet(snapshot) or _opponent_checked_to_hero(snapshot):
            return _bet_or_check(snapshot, 50, "trips_top_boat_river_bet_half")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, "trips_top_boat_river_check")
    if _can_bet(snapshot):
        return _bet_or_check(snapshot, 50, "trips_top_boat_river_bet_half")
    return Action(ActionKind.CHECK, "trips_top_boat_river_check_heuristic")


def _decide_trips_on_board(snapshot: HandSnapshot) -> Action | None:
    """Turn/river lines when the board itself has trips."""
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if board_trips_rank(board) is None:
        return None
    if snapshot.street not in ("turn", "river"):
        return None

    if hero_has_quads_on_trips_board(hole_cards=hole, board_cards=board):
        return _never_fold_action(snapshot, 50, "trips_board_quads")

    tier = trips_board_boat_tier(hole_cards=hole, board_cards=board)
    if snapshot.street == "turn":
        if tier is None:
            if _facing_bet(snapshot):
                return Action(ActionKind.FOLD, "trips_board_air_fold")
            if _can_check(snapshot):
                return Action(ActionKind.CHECK, "trips_board_air_check")
            return Action(ActionKind.FOLD, "trips_board_air_fold")
        return _decide_turn_trips_boat(
            snapshot,
            invulnerable=trips_board_boat_invulnerable(
                hole_cards=hole, board_cards=board
            ),
        )

    turn_board = board[:4]
    had_boat_on_turn = (
        trips_board_boat_tier(hole_cards=hole, board_cards=turn_board) is not None
    )
    if tier == "top":
        return _decide_river_top_boat(snapshot)
    if tier in ("second", "worse"):
        return _decide_river_second_boat(snapshot, rivered=not had_boat_on_turn)
    if _facing_bet(snapshot):
        return Action(ActionKind.FOLD, "trips_board_air_fold")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, "trips_board_air_check")
    return Action(ActionKind.FOLD, "trips_board_air_fold")


def _decide_board_trips_and_dp_boat(snapshot: HandSnapshot) -> Action | None:
    chop = _decide_board_quads_chop(snapshot)
    if chop is not None:
        return chop
    trips_board = _decide_trips_on_board(snapshot)
    if trips_board is not None:
        return trips_board
    delayed_trips = _trips_checked_through_line(snapshot)
    if delayed_trips is not None:
        return delayed_trips
    wt = _decide_weak_board_trips(snapshot)
    if wt is not None:
        return wt
    st = _decide_strong_board_trips(snapshot)
    if st is not None:
        return st
    return _decide_double_paired_nut_boat(snapshot)


def _decide_double_paired_nut_boat(snapshot: HandSnapshot) -> Action | None:
    """Nut full house on double-paired board: 33% or 75% pot; never fold."""
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    pct = double_paired_nut_boat_bet_pct(hole_cards=hole, board_cards=board)
    if pct is None:
        return None
    if _facing_bet(snapshot):
        return _raise_or_call(snapshot, pct, "dp_nut_boat_vs_bet")
    if _can_bet(snapshot) or _opponent_checked_to_hero(snapshot):
        return _bet_or_check(snapshot, pct, "dp_nut_boat_bet")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, "dp_nut_boat_check")
    if _facing_bet(snapshot):
        return _raise_or_call(snapshot, pct, "dp_nut_boat_vs_bet")
    return Action(ActionKind.CALL, "dp_nut_boat_call")


def _hero_two_pair_set_line(snapshot: HandSnapshot) -> Action:
    pfr_in_front = _spec_pfr_aggressing(snapshot)
    if snapshot.street == "flop":
        return _small_pair_set_flop(snapshot, pfr_in_front=pfr_in_front)
    return _small_pair_set_turn_river(snapshot, pfr_in_front=pfr_in_front)


def _decide_hero_two_pair(snapshot: HandSnapshot) -> Action | None:
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if not hero_two_pair_both_hole_cards(hole_cards=hole, board_cards=board):
        return None

    boat = has_full_house_or_better(hole_cards=hole, board_cards=board)
    scary = four_to_flush(board) or four_to_straight(board)
    paired = board_has_paired_rank(board)
    top = hero_top_two_pair(hole_cards=hole, board_cards=board)
    strong_two = top or hero_top_bottom_two_pair(
        hole_cards=hole, board_cards=board
    )

    if boat:
        dp = _decide_board_trips_and_dp_boat(snapshot)
        if dp is not None:
            return dp
        return _hero_two_pair_set_line(snapshot)
    # Board pair higher than our lower hole pair: that pair does not play.
    if hero_two_pair_counterfeited(hole_cards=hole, board_cards=board):
        return None
    # 4-flush / 4-straight: check down; turn calls use set-mine implied odds to boat.
    if scary:
        return _checkdown_action(
            snapshot,
            prefix="two_pair_scary",
            turn_set_boat_odds=snapshot.street == "turn",
        )
    # Flush completed on the turn: check, then use normal river two-pair rules.
    if snapshot.street == "turn" and _board_has_flush_cards(board):
        return _checkdown_action(
            snapshot,
            prefix="two_pair_flush",
            turn_set_boat_odds=True,
        )
    turn_barrel = _two_pair_turn_flush_miss_line(snapshot)
    if turn_barrel is not None:
        return turn_barrel
    if _limped_flop_checked_to_hero(snapshot):
        return _bet_or_check(
            snapshot,
            _LIMPED_FLOP_TWO_PAIR_PLUS_LEAD_PCT,
            "two_pair_flop_limped_bet",
        )
    delayed = _two_pair_checked_through_line(snapshot)
    if delayed is not None:
        return delayed
    facing_bet = _two_pair_facing_bet_line(snapshot)
    if facing_bet is not None:
        return facing_bet
    # River check, then a bet: call ≤75% pot, fold to bigger.
    if (
        snapshot.street == "river"
        and not paired
        and not scary
        and _facing_bet(snapshot)
        and (snapshot.hero_street_bet or 0.0) <= 0.05
        and (snapshot.hero_checked or not strong_two)
    ):
        if _bet_lte_75_pot(snapshot):
            return Action(ActionKind.CALL, "two_pair_river_check_call_75")
        return Action(ActionKind.FOLD, "two_pair_river_check_fold_over_75")
    # Weak two pair (e.g. middle+bottom) — passive half-pot line.
    if not strong_two:
        return _two_pair_passive_line(snapshot)
    if paired:
        return _two_pair_passive_line(snapshot)
    return _hero_two_pair_set_line(snapshot)


def _small_pair_set_flop(
    snapshot: HandSnapshot,
    *,
    pfr_in_front: bool,
) -> Action:
    facing = _facing_bet(snapshot)
    scary = _scary_board_no_boat(
        snapshot,
        check_overcard=False,
        check_straight_flush=False,
    )
    if scary and not has_full_house_or_better(
        hole_cards=snapshot.hero_hole_cards,
        board_cards=snapshot.board_cards,
    ):
        return _checkdown_action(snapshot, prefix="set_flop_scary")

    if facing:
        return _raise_or_call(snapshot, 50, "set_flop_raise_vs_bet")
    if _limped_flop_checked_to_hero(snapshot):
        return _bet_or_check(
            snapshot,
            _LIMPED_FLOP_TWO_PAIR_PLUS_LEAD_PCT,
            "set_flop_limped_bet",
        )
    if pfr_in_front and _opponent_checked_to_hero(snapshot):
        return _bet_or_check(snapshot, 50, "set_flop_bet_pfr_checked")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, "set_flop_check_pfr_behind")
    return Action(ActionKind.CHECK, "set_flop_check_heuristic")


def _street_start_pot(snapshot: HandSnapshot) -> float:
    """Pot before this street's wagers, recovering from a pot that already includes them."""
    pot = _pot(snapshot)
    visible = 0.0
    for s in snapshot.seats.values():
        if s.occupied:
            visible += s.street_bet or 0.0
    recovered = pot - visible
    if recovered > 0.05:
        return recovered
    displayed = snapshot.pot_displayed or 0.0
    if displayed > 0.05:
        return displayed
    return pot


def _hero_raised_this_street(snapshot: HandSnapshot) -> bool:
    """True when hero's current street wager is a raise, not a first-in bet."""
    hero_bet = _hero_street_bet_amount_or_seat(snapshot)
    if hero_bet <= 0.05:
        return False
    for s in snapshot.seats.values():
        if s.is_hero or not s.occupied:
            continue
        bet = s.street_bet or 0.0
        if 0.05 < bet < hero_bet - 0.05:
            return True
    return hero_bet > _street_start_pot(snapshot) + 0.05


def _unpaired_boat_river_facing_3bet(snapshot: HandSnapshot) -> bool:
    hero_bet = _hero_street_bet_amount_or_seat(snapshot)
    if hero_bet <= 0.05 or not _facing_bet(snapshot):
        return False
    if _villain_max_street_bet(snapshot) <= hero_bet + 0.05:
        return False
    if len(_street_wager_levels(snapshot)) >= 3:
        return True
    return _hero_raised_this_street(snapshot)


def _small_pair_set_turn_river(
    snapshot: HandSnapshot,
    *,
    pfr_in_front: bool,
) -> Action:
    scary = _scary_board_no_boat(
        snapshot,
        check_overcard=False,
        check_straight_flush=False,
    )
    boat = has_full_house_or_better(
        hole_cards=snapshot.hero_hole_cards,
        board_cards=snapshot.board_cards,
    )
    if scary and not boat:
        return _checkdown_action(
            snapshot,
            prefix="set_scary",
            turn_set_boat_odds=snapshot.street == "turn",
        )

    pot = _pot(snapshot)
    stack = _hero_stack(snapshot)
    if snapshot.street == "turn":
        if stack <= pot + 0.05:
            return _raise_or_call(snapshot, 100, "set_turn_jam")
        if pfr_in_front:
            return _bet_or_check(snapshot, 75, "set_turn_bet_pfr_front")
        return _bet_or_check(snapshot, 75, "set_turn_bet")

    if snapshot.street == "river":
        if _facing_bet(snapshot):
            hole = snapshot.hero_hole_cards
            if boat and pocket_pair_rank(hole) is None:
                if _unpaired_boat_river_facing_3bet(snapshot):
                    return _raise_or_call(
                        snapshot, 100, "unpaired_boat_river_4bet_100"
                    )
                return _raise_or_call(
                    snapshot, 75, "unpaired_boat_river_raise_75"
                )
            return _raise_or_call(snapshot, 100, "set_river_raise_vs_aggression")
        return _bet_or_check(snapshot, 75, "set_river_bet")

    return _small_pair_set_flop(snapshot, pfr_in_front=pfr_in_front)


def _infer_pfr_in_front(snapshot: HandSnapshot) -> bool:
    """Fallback when preflop raiser anchor is unknown."""
    if _facing_bet(snapshot):
        return True
    if _opponent_checked_to_hero(snapshot):
        return True
    return False


def _limped_preflop_pot(snapshot: HandSnapshot) -> bool:
    """Preflop had no raise (limps/calls only)."""
    return snapshot.preflop_raiser_anchor is None


def _limped_flop_checked_through(snapshot: HandSnapshot) -> bool:
    """Limped pot, flop had no bet (tracker marks check_check on flop→turn)."""
    return (
        _limped_preflop_pot(snapshot)
        and snapshot.street == "turn"
        and snapshot.premium_top_set_flop_line == "check_check"
    )


def _made_hand_turn_lead_pct(snapshot: HandSnapshot, *, default: int = 75) -> int:
    if _limped_flop_checked_through(snapshot):
        return 100
    return default


def _limped_flop_checked_to_hero(snapshot: HandSnapshot) -> bool:
    if not _limped_preflop_pot(snapshot) or snapshot.street != "flop":
        return False
    if _facing_bet(snapshot):
        return False
    return _can_bet(snapshot) or _opponent_checked_to_hero(snapshot)


_LIMPED_FLOP_TWO_PAIR_PLUS_LEAD_PCT = 100


def _preflop_raiser_seat(snapshot: HandSnapshot):
    anchor = snapshot.preflop_raiser_anchor
    if not anchor:
        return None
    return snapshot.seats.get(anchor)


def _spec_pfr_checked_to_hero(snapshot: HandSnapshot) -> bool:
    pfr = _preflop_raiser_seat(snapshot)
    if pfr is None or not pfr.occupied or pfr.folded:
        return _opponent_checked_to_hero(snapshot)
    if pfr.checked:
        return True
    return _opponent_checked_to_hero(snapshot)


def _spec_check_behind_pfr(snapshot: HandSnapshot) -> bool:
    """PFR still in; we may check while waiting on / behind the raiser."""
    if _facing_bet(snapshot):
        return False
    pfr = _preflop_raiser_seat(snapshot)
    if pfr is None or not pfr.occupied or pfr.folded:
        return False
    if pfr.checked:
        return False
    if _spec_pfr_checked_to_hero(snapshot):
        return False
    return _can_check(snapshot)


def _spec_pfr_aggressing(snapshot: HandSnapshot) -> bool:
    pfr = _preflop_raiser_seat(snapshot)
    if pfr is None or not pfr.occupied or pfr.folded:
        return _infer_pfr_in_front(snapshot)
    pfr_bet = pfr.street_bet or 0.0
    if _facing_bet(snapshot):
        vmax = _villain_max_street_bet(snapshot)
        return vmax <= pfr_bet + 0.05 or pfr_bet >= vmax - 0.05
    return _spec_pfr_checked_to_hero(snapshot)


_MINE_PAIR_OVERPAIR_TURN_PCT = 50
_MINE_PAIR_OVERPAIR_RIVER_PCT = 50
_MINE_PAIR_OVERPAIR_PFR_CHECK_PCT = 50


def _mine_pair_still_overpair(snapshot: HandSnapshot) -> bool:
    return hero_pocket_overpair(
        hole_cards=snapshot.hero_hole_cards,
        board_cards=snapshot.board_cards,
    )


def _mine_pair_demoted_from_overpair(snapshot: HandSnapshot) -> bool:
    """Pocket pair lost overpair (board overcard); not a set."""
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    pr = pocket_pair_rank(hole)
    if pr is None or has_set_on_board(hole_cards=hole, board_cards=board):
        return False
    if _mine_pair_still_overpair(snapshot):
        return False
    return board_has_overcard_to_pair(board, pr)


def _mine_pair_lost_flop_overpair(snapshot: HandSnapshot) -> bool:
    """Flopped an overpair, then a turn/river overcard took it away."""
    board = snapshot.board_cards
    if len(board) < 4:
        return False
    if not hero_pocket_overpair(
        hole_cards=snapshot.hero_hole_cards,
        board_cards=board[:3],
    ):
        return False
    return _mine_pair_demoted_from_overpair(snapshot)


_MINE_PAIR_POSTFLOP_SET_ODDS = 25


def _mine_pair_set_odds_call_ok(snapshot: HandSnapshot) -> bool:
    """Flop/turn: call only vs ≤33% pot and 25:1 implied set odds."""
    if snapshot.street not in ("flop", "turn") and snapshot.board_card_count not in (
        3,
        4,
    ):
        return False
    if snapshot.street == "river" or snapshot.board_card_count >= 5:
        return False
    if not _bet_lte_33_pot(snapshot):
        return False
    if (
        clean_set_mine_outs(
            hole_cards=snapshot.hero_hole_cards,
            board_cards=snapshot.board_cards,
        )
        <= 0
    ):
        return False
    return _preflop_implied_call_ok(
        snapshot, multiplier=_MINE_PAIR_POSTFLOP_SET_ODDS
    )


def _decide_mine_pair_demoted(snapshot: HandSnapshot) -> Action:
    """Pocket pair with no set: check down; call ≤33% pot with 25:1 set odds."""
    prefix = "mine_pair_demoted"
    if _facing_bet(snapshot):
        if _mine_pair_set_odds_call_ok(snapshot):
            return Action(ActionKind.CALL, f"{prefix}_call_set_odds")
        return Action(ActionKind.FOLD, f"{prefix}_fold_set_odds")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"{prefix}_check")
    return Action(ActionKind.FOLD, f"{prefix}_fold")


def _decide_mine_pair_lost_overpair(snapshot: HandSnapshot) -> Action:
    """Flopped overpair, later overcard: check down and fold to any bet."""
    prefix = "mine_overpair_lost"
    if _facing_bet(snapshot):
        return Action(ActionKind.FOLD, f"{prefix}_fold_any_bet")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"{prefix}_check")
    return Action(ActionKind.FOLD, f"{prefix}_fold")


def _mine_pair_overpair_facing_aggression(
    snapshot: HandSnapshot,
    *,
    prefix: str,
) -> Action | None:
    if not _facing_bet(snapshot):
        return None
    street = snapshot.street
    if street in ("turn", "river") and board_has_paired_rank(snapshot.board_cards):
        return Action(ActionKind.FOLD, f"{prefix}_{street}_fold_paired")
    if _facing_a_raise(snapshot):
        return Action(ActionKind.FOLD, f"{prefix}_fold_raise")
    if _bet_lte_half_pot(snapshot):
        return Action(ActionKind.CALL, f"{prefix}_{street}_call_half")
    return Action(ActionKind.FOLD, f"{prefix}_{street}_fold_over_half")


def _mine_pair_overpair_bet_pct(snapshot: HandSnapshot, *, pfr_checked: bool) -> int:
    street = snapshot.street
    if pfr_checked and not _limped_preflop_pot(snapshot):
        return _MINE_PAIR_OVERPAIR_PFR_CHECK_PCT
    if street == "flop":
        return _LIMPED_FLOP_TWO_PAIR_PLUS_LEAD_PCT if _limped_preflop_pot(snapshot) else _MINE_PAIR_OVERPAIR_PFR_CHECK_PCT
    if street == "turn":
        return _MINE_PAIR_OVERPAIR_TURN_PCT
    if street == "river":
        return _MINE_PAIR_OVERPAIR_RIVER_PCT
    return _MINE_PAIR_OVERPAIR_TURN_PCT


def _decide_mine_pair_overpair(snapshot: HandSnapshot) -> Action:
    """22–JJ overpair: call ≤½ pot (fold any turn/river bet on a paired board)."""
    prefix = "mine_overpair"
    limped = _limped_preflop_pot(snapshot)
    pfr_checked = _spec_pfr_checked_to_hero(snapshot)

    if _mine_pair_lost_flop_overpair(snapshot):
        return _decide_mine_pair_lost_overpair(snapshot)

    facing = _mine_pair_overpair_facing_aggression(snapshot, prefix=prefix)
    if facing is not None:
        return facing

    if snapshot.street == "flop":
        if limped and _limped_flop_checked_to_hero(snapshot):
            return _bet_or_check(
                snapshot,
                _LIMPED_FLOP_TWO_PAIR_PLUS_LEAD_PCT,
                f"{prefix}_flop_limped_bet",
            )
        if not limped:
            if pfr_checked:
                return _bet_or_check(
                    snapshot,
                    _MINE_PAIR_OVERPAIR_PFR_CHECK_PCT,
                    f"{prefix}_flop_pfr_checked_bet",
                )
            if _spec_check_behind_pfr(snapshot):
                return Action(ActionKind.CHECK, f"{prefix}_flop_check_behind_pfr")
            if _can_check(snapshot):
                return Action(ActionKind.CHECK, f"{prefix}_flop_check_pfr")
            return Action(ActionKind.CHECK, f"{prefix}_flop_check_heuristic")

    pct = _mine_pair_overpair_bet_pct(snapshot, pfr_checked=pfr_checked)
    if _can_bet(snapshot) or _opponent_checked_to_hero(snapshot):
        return _bet_or_check(snapshot, pct, f"{prefix}_{snapshot.street}_bet")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"{prefix}_{snapshot.street}_check")
    return Action(ActionKind.FOLD, f"{prefix}_fold")


def _decide_small_pair_postflop(snapshot: HandSnapshot) -> Action:
    board = snapshot.board_cards
    dp = _decide_board_trips_and_dp_boat(snapshot)
    if dp is not None:
        return dp
    hole = snapshot.hero_hole_cards
    if has_set_on_board(hole_cards=hole, board_cards=board):
        pfr_in_front = _infer_pfr_in_front(snapshot)
        if snapshot.street == "flop":
            return _small_pair_set_flop(snapshot, pfr_in_front=pfr_in_front)
        return _small_pair_set_turn_river(snapshot, pfr_in_front=pfr_in_front)

    if _mine_pair_still_overpair(snapshot):
        return _decide_mine_pair_overpair(snapshot)

    if _mine_pair_lost_flop_overpair(snapshot):
        return _decide_mine_pair_lost_overpair(snapshot)

    if _mine_pair_demoted_from_overpair(snapshot):
        return _decide_mine_pair_demoted(snapshot)

    if _facing_bet(snapshot):
        return Action(ActionKind.FOLD, "small_pair_no_set_fold")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, "small_pair_no_set_check")
    return Action(ActionKind.FOLD, "small_pair_no_set_fold")


def _premium_flopped_set(snapshot: HandSnapshot) -> bool:
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    return pocket_pair_rank(hole) is not None and has_set_on_board(
        hole_cards=hole, board_cards=board
    )


def _premium_set_overcard_on_flop(snapshot: HandSnapshot, set_rank: int) -> bool:
    flop = snapshot.board_cards[:3]
    return board_has_overcard_to_pair(flop, set_rank)


def _premium_set_lead_pct(board: list[str], set_rank: int) -> int:
    return 75 if board_has_overcard_to_pair(board, set_rank) else 33


def _decide_premium_overcard_set(snapshot: HandSnapshot, set_rank: int) -> Action:
    if _facing_villain_raise_over_hero(snapshot):
        return _raise_or_call(snapshot, 100, "premium_set_oc_xr")
    if _facing_bet(snapshot):
        return _raise_or_call(snapshot, 33, "premium_set_oc_vs_bet")
    if _limped_flop_checked_to_hero(snapshot):
        return _bet_or_check(
            snapshot,
            _LIMPED_FLOP_TWO_PAIR_PLUS_LEAD_PCT,
            "premium_set_oc_bet",
        )
    lead = 33
    return _bet_or_check(snapshot, lead, "premium_set_oc_bet")


def _decide_premium_top_set(snapshot: HandSnapshot, set_rank: int) -> Action:
    board = snapshot.board_cards
    street = snapshot.street
    line = snapshot.premium_top_set_flop_line
    lead_pct = _premium_set_lead_pct(board, set_rank)

    if _facing_villain_raise_over_hero(snapshot):
        return _raise_or_call(snapshot, 75, "premium_top_set_xr")

    if street == "flop":
        if _facing_bet(snapshot):
            return Action(ActionKind.CALL, "premium_top_set_flop_call")
        if _limped_flop_checked_to_hero(snapshot):
            return _bet_or_check(
                snapshot,
                _LIMPED_FLOP_TWO_PAIR_PLUS_LEAD_PCT,
                "premium_top_set_flop_limped_bet",
            )
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, "premium_top_set_flop_check")
        return Action(ActionKind.FOLD, "premium_top_set_flop_fold")

    if street == "turn" and line == "called":
        if _facing_bet(snapshot):
            return Action(ActionKind.CALL, "premium_top_set_turn_call")
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, "premium_top_set_turn_check")

    if not _facing_bet(snapshot) and (
        _can_bet(snapshot) or _opponent_checked_to_hero(snapshot)
    ):
        return _bet_or_check(
            snapshot, lead_pct, f"premium_top_set_{street}_bet"
        )

    if _facing_bet(snapshot):
        return Action(ActionKind.CALL, f"premium_top_set_{street}_call")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"premium_top_set_{street}_check")
    return Action(ActionKind.FOLD, f"premium_top_set_{street}_fold")


def _decide_premium_postflop(snapshot: HandSnapshot) -> Action:
    dp = _decide_board_trips_and_dp_boat(snapshot)
    if dp is not None:
        return dp
    pr = pocket_pair_rank(snapshot.hero_hole_cards)
    if pr is None:
        return Action(ActionKind.FOLD, "premium_not_pair")
    if _premium_flopped_set(snapshot):
        if _premium_set_overcard_on_flop(snapshot, pr):
            return _decide_premium_overcard_set(snapshot, pr)
        return _decide_premium_top_set(snapshot, pr)
    if _premium_scary_board(snapshot, pr):
        return _checkdown_action(snapshot, prefix="premium_scary")
    if _premium_overpair_only(snapshot):
        raised = _pair_overpair_facing_raise(snapshot, prefix="premium")
        if raised is not None:
            return raised
    return _value_line_action(snapshot, prefix="premium")


def _ak_has_playable_pair(snapshot: HandSnapshot) -> bool:
    return hero_pair_rank(
        hole_cards=snapshot.hero_hole_cards,
        board_cards=snapshot.board_cards,
    ) is not None


def _ak_value_made(snapshot: HandSnapshot) -> bool:
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if _ak_has_playable_pair(snapshot):
        return True
    if has_made_straight(hole_cards=hole, board_cards=board):
        return True
    if has_made_flush(hole_cards=hole, board_cards=board):
        return True
    return False


def _postflop_heads_up_in_hand(snapshot: HandSnapshot) -> bool:
    n = sum(
        1 for s in snapshot.seats.values() if s.occupied and not s.folded
    )
    return n == 2


def _flop_check_check_line(snapshot: HandSnapshot) -> bool:
    return snapshot.premium_top_set_flop_line == "check_check"


def _hu_street_in_position(snapshot: HandSnapshot) -> bool:
    return snapshot.hero_to_act and _opponent_checked_to_hero(snapshot)


def _decide_ak_hu_missed_flop(snapshot: HandSnapshot) -> Action | None:
    """HU AK/AQo high: delay stab after flop check-check; fold to aggression."""
    key = hole_cards_key(snapshot.hero_hole_cards)
    if key not in AK_HANDS and key not in AQO_HANDS:
        return None
    if not _postflop_heads_up_in_hand(snapshot):
        return None
    if _ak_value_made(snapshot):
        return None

    street = snapshot.street

    if street == "flop":
        if _facing_bet(snapshot):
            return Action(ActionKind.FOLD, "ak_hu_miss_flop_fold")
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, "ak_hu_miss_flop_check")
        return Action(ActionKind.FOLD, "ak_hu_miss_flop_fold")

    if not _flop_check_check_line(snapshot):
        return None

    if _facing_bet(snapshot):
        return Action(ActionKind.FOLD, "ak_hu_miss_fold_to_aggression")

    if street == "turn":
        if _hu_street_in_position(snapshot):
            return _bet_or_check(snapshot, 50, "ak_hu_ip_delay_turn_bet")
        if _can_bet(snapshot) or _opponent_checked_to_hero(snapshot):
            return _bet_or_check(snapshot, 50, "ak_hu_oop_delay_turn_bet")
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, "ak_hu_oop_delay_turn_check")
        return None

    if street == "river":
        if _hu_street_in_position(snapshot):
            return _bet_or_check(snapshot, 50, "ak_hu_ip_delay_river_bet")
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, "ak_hu_oop_delay_river_check")
        return Action(ActionKind.FOLD, "ak_hu_oop_delay_river_fold")

    return None


_RANK_K = 13
_RANK_Q = 12
_RANK_A = 14

AQO_THREE_BET_CALL_MAX_BB = 10.0
AQO_SHORT_VILLAIN_JAM_MAX_BB = 20.0


def _board_has_rank(board: list[str], rank: int) -> bool:
    return any(card_rank(c) == rank for c in board)


def _aqo_flopped_strong_top_pair(snapshot: HandSnapshot) -> bool:
    """Top pair A, or Q when the board has no king."""
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    pair_rank = hero_pair_rank(hole_cards=hole, board_cards=board)
    if pair_rank is None:
        return False
    if pair_rank == _RANK_A:
        return True
    if pair_rank == _RANK_Q and not _board_has_rank(board, _RANK_K):
        return True
    return False


def _aqo_flopped_queen_with_king_board(snapshot: HandSnapshot) -> bool:
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    pair_rank = hero_pair_rank(hole_cards=hole, board_cards=board)
    return pair_rank == _RANK_Q and _board_has_rank(board, _RANK_K)


def _hero_is_preflop_raiser(snapshot: HandSnapshot) -> bool:
    hero = next((s for s in snapshot.seats.values() if s.is_hero), None)
    if hero is None or not snapshot.preflop_raiser_anchor:
        return False
    return hero.anchor == snapshot.preflop_raiser_anchor


def _aqo_called_preflop_3bet(snapshot: HandSnapshot) -> bool:
    """AQ called a 3bet: 3bet pot and we are not the last preflop raiser."""
    return bool(snapshot.preflop_3bet) and not _hero_is_preflop_raiser(snapshot)


def _aqo_just_queen_no_ace_or_king(snapshot: HandSnapshot) -> bool:
    """Pair of queens, and the board has no ace or king."""
    board = snapshot.board_cards
    if not _board_has_rank(board, _RANK_Q):
        return False
    if _board_has_rank(board, _RANK_A) or _board_has_rank(board, _RANK_K):
        return False
    hole = snapshot.hero_hole_cards
    return any(card_rank(c) == _RANK_Q for c in hole)


def _decide_aqo_3bet_queen_check_call(snapshot: HandSnapshot) -> Action:
    """Called a 3bet, flopped Q with no A/K: check-call; fold raises and big bets."""
    prefix = "aqo_3bet_q"
    if _facing_a_raise(snapshot):
        return Action(ActionKind.FOLD, f"{prefix}_fold_raise")
    street = snapshot.street
    if _facing_bet(snapshot):
        if street == "flop":
            if _bet_lte_75_pot(snapshot):
                return Action(ActionKind.CALL, f"{prefix}_flop_call_75")
            return Action(ActionKind.FOLD, f"{prefix}_flop_fold_over_75")
        if _bet_lte_half_pot(snapshot):
            return Action(ActionKind.CALL, f"{prefix}_{street}_call_half")
        return Action(ActionKind.FOLD, f"{prefix}_{street}_fold_over_half")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"{prefix}_{street}_check")
    return Action(ActionKind.FOLD, f"{prefix}_{street}_fold")


def _preflop_active_players(snapshot: HandSnapshot) -> int:
    return sum(1 for s in snapshot.seats.values() if s.occupied and not s.folded)


def _lone_villain_stack_bb(snapshot: HandSnapshot, *, bb_size: float) -> float | None:
    stacks: list[float] = []
    for s in snapshot.seats.values():
        if not s.occupied or s.folded or s.is_hero:
            continue
        if s.stack is not None:
            stacks.append(float(s.stack))
    if len(stacks) != 1 or bb_size <= 0:
        return None
    return stacks[0] / bb_size


def _aqo_facing_preflop_3bet(snapshot: HandSnapshot, *, bb_size: float) -> bool:
    if not _facing_bet(snapshot):
        return False
    if facing_3bet_after_hero_open(snapshot, bb_size=bb_size):
        return True
    if _hero_facing_preflop_reraise(snapshot, bb_size=bb_size):
        return True
    tiers = preflop_raise_tiers(snapshot, bb_size=bb_size)
    if len(tiers) < 2:
        return False
    hero_seat = next((s for s in snapshot.seats.values() if s.is_hero), None)
    if hero_seat is None:
        return False
    hb = hero_seat.street_bet or 0.0
    return _villain_max_street_bet(snapshot) > hb + 0.02


def _aqo_jam_vs_short_3bet(snapshot: HandSnapshot, *, bb_size: float) -> bool:
    if _preflop_active_players(snapshot) != 2:
        return False
    vil_bb = _lone_villain_stack_bb(snapshot, bb_size=bb_size)
    if vil_bb is None or vil_bb > AQO_SHORT_VILLAIN_JAM_MAX_BB + 0.05:
        return False
    return _aqo_facing_preflop_3bet(snapshot, bb_size=bb_size)


def _decide_aqo_passive_postflop(snapshot: HandSnapshot) -> Action:
    """Q on K-high board: second pair. Check-fold; do not lead or call."""
    prefix = "aqo_passive"
    if _facing_bet(snapshot) or _facing_villain_raise_over_hero(snapshot):
        return Action(ActionKind.FOLD, f"{prefix}_{snapshot.street}_fold")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"{prefix}_{snapshot.street}_check")
    return Action(ActionKind.FOLD, f"{prefix}_{snapshot.street}_fold")

    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"{prefix}_check")
    return Action(ActionKind.FOLD, f"{prefix}_fold")


def _aq_deep_suited_ace(snapshot: HandSnapshot) -> bool:
    """Deep stacks: AQs is only a suited ace, so the AK top-pair lines stand down."""
    if hole_cards_key(snapshot.hero_hole_cards) != "AQs":
        return False
    return _any_deep_stack(snapshot)


def _decide_aqo_postflop(snapshot: HandSnapshot) -> Action:
    dp = _decide_board_trips_and_dp_boat(snapshot)
    if dp is not None:
        return dp
    if _aqo_called_preflop_3bet(snapshot) and _aqo_just_queen_no_ace_or_king(snapshot):
        return _decide_aqo_3bet_queen_check_call(snapshot)
    if _aq_deep_suited_ace(snapshot):
        return _decide_suited_connector_postflop(snapshot)
    if _aqo_flopped_strong_top_pair(snapshot):
        return _decide_ak_postflop(snapshot)
    if _aqo_flopped_queen_with_king_board(snapshot):
        return _decide_aqo_passive_postflop(snapshot)
    draw = _decide_spec_combo_draw_line(snapshot, prefix="aqo")
    if draw is not None:
        return draw
    hu_miss = _decide_ak_hu_missed_flop(snapshot)
    if hu_miss is not None:
        return hu_miss
    if _facing_bet(snapshot):
        return Action(ActionKind.FOLD, "aqo_miss_fold")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, "aqo_miss_check")
    return Action(ActionKind.FOLD, "aqo_miss_fold")


def _decide_aqo_preflop(snapshot: HandSnapshot) -> Action:
    key = hole_cards_key(snapshot.hero_hole_cards)
    if key not in AQO_HANDS:
        return Action(ActionKind.FOLD, "aqo_preflop_out")
    bb_size = _preflop_bb_size(snapshot)
    jam = _preflop_short_jam_call_fold(snapshot, key)
    if jam is not None:
        return jam

    if preflop_facing_4bet_plus(snapshot, bb_size=bb_size):
        return Action(ActionKind.FOLD, f"aqo_fold_vs_4bet_{key}")

    if voluntary_raise_present(snapshot, bb_size=bb_size) and _facing_bet(snapshot):
        if _aqo_jam_vs_short_3bet(snapshot, bb_size=bb_size):
            return Action(
                ActionKind.RAISE,
                f"aqo_jam_vs_short_3bet_{key}",
                raise_pot_percent=SIMPLE_FOUR_BET_PLUS_POT_PERCENT,
            )
        if _aqo_facing_preflop_3bet(snapshot, bb_size=bb_size):
            three_bb = _villain_max_street_bet(snapshot) / bb_size
            if three_bb <= AQO_THREE_BET_CALL_MAX_BB + 0.05:
                return Action(ActionKind.CALL, f"aqo_call_vs_3bet_{key}")
            return Action(ActionKind.FOLD, f"aqo_fold_vs_big_3bet_{key}")
        return Action(ActionKind.CALL, f"aqo_call_vs_open_{key}")

    if not voluntary_raise_present(snapshot, bb_size=bb_size):
        if is_preflop_spot(snapshot):
            return _open_raise(snapshot, f"aqo_open_{key}")

    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"aqo_check_{key}")
    return Action(ActionKind.FOLD, f"aqo_fold_{key}")


def _decide_ak_postflop(snapshot: HandSnapshot) -> Action:
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    dp = _decide_board_trips_and_dp_boat(snapshot)
    if dp is not None:
        return dp
    if ak_straight_on_four_flush_no_blocker(hole_cards=hole, board_cards=board):
        return _checkdown_action(snapshot, prefix="ak_vuln_straight")

    two_pair = _decide_hero_two_pair(snapshot)
    if two_pair is not None:
        return two_pair

    hu_miss = _decide_ak_hu_missed_flop(snapshot)
    if hu_miss is not None:
        return hu_miss

    if not _ak_value_made(snapshot):
        if _facing_bet(snapshot):
            return Action(ActionKind.FOLD, "ak_air_fold")
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, "ak_air_check")
        return Action(ActionKind.FOLD, "ak_air_fold")

    scary = four_to_straight(board) or four_to_flush(board)
    if scary and not has_full_house_or_better(hole_cards=hole, board_cards=board):
        if not has_made_straight(hole_cards=hole, board_cards=board) and not has_made_flush(
            hole_cards=hole, board_cards=board
        ):
            return _checkdown_action(snapshot, prefix="ak_scary")
        if _scary_board_no_boat(snapshot, check_overcard=False):
            return _checkdown_action(snapshot, prefix="ak_scary_made")

    if _ak_one_pair_only(snapshot):
        raised = _pair_overpair_facing_raise(snapshot, prefix="ak")
        if raised is not None:
            return raised
    return _value_line_action(snapshot, prefix="ak")


def _preflop_bb_size(snapshot: HandSnapshot) -> float:
    """BB still on the blind: that post is the BB, even if a 2bb open looks like BB."""
    layout = _load_table_layout(snapshot)
    bb_cue = hero_is_big_blind_preflop(snapshot, layout)
    if snapshot.street == "preflop" and bb_cue:
        hb = hero_street_bet_amount(snapshot)
        vmax = 0.0
        for s in snapshot.seats.values():
            if s.occupied and not s.folded and not s.is_hero:
                vmax = max(vmax, s.street_bet or 0.0)
        if hb > 0.05 and vmax > hb + 0.03:
            return hb
    return infer_bb_size(snapshot) or 1.0


def _sb_limped_half_bb_complete_spot(snapshot: HandSnapshot) -> bool:
    """SB facing ~½ bb to complete after limps; not when BB (or anyone) has raised."""
    bb_size = infer_bb_size(snapshot)
    if bb_size is None or bb_size < 0.01:
        return False
    if voluntary_raise_present(snapshot, bb_size=bb_size):
        return False
    if count_limpers(snapshot, bb_size=bb_size) < 1:
        return False
    layout = _load_table_layout(snapshot)
    hero_pos = hero_position_8max_with_fallback(snapshot, layout)
    if hero_pos != "SB":
        return False
    to_call = snapshot.to_call or 0.0
    if to_call <= 0.01:
        return False
    return to_call <= bb_size * 0.55 + 0.05


def _decide_sb_limped_cheap_complete(snapshot: HandSnapshot) -> Action | None:
    if not _sb_limped_half_bb_complete_spot(snapshot):
        return None
    key = hole_cards_key(snapshot.hero_hole_cards)
    # Playable hands keep their own lines; QQ+/AK open rather than complete.
    if key in PLAYABLE or key in PREMIUM_PAIRS or key in AK_HANDS:
        return None
    if not sb_limped_complete_call_shape(key):
        return None
    if _facing_bet(snapshot):
        return Action(ActionKind.CALL, f"sb_limp_complete_call_{key}")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"sb_limp_complete_check_{key}")
    return None


def _btn_unraised_limp_spot(snapshot: HandSnapshot) -> bool:
    """BTN facing ~1 bb after limps; not when anyone has raised, and not first-in."""
    if snapshot.street != "preflop":
        return False
    bb_size = infer_bb_size(snapshot)
    if bb_size is None or bb_size < 0.01:
        return False
    if voluntary_raise_present(snapshot, bb_size=bb_size):
        return False
    if count_limpers(snapshot, bb_size=bb_size) < 1:
        return False
    layout = _load_table_layout(snapshot)
    if hero_position_8max_with_fallback(snapshot, layout) != "BTN":
        return False
    to_call = snapshot.to_call or 0.0
    if to_call <= 0.01:
        return False
    return to_call <= bb_size + 0.08


def _decide_btn_limp_same_as_sb(snapshot: HandSnapshot) -> Action | None:
    """BTN limps the same complete range SB uses in a limped pot."""
    if not _btn_unraised_limp_spot(snapshot):
        return None
    key = hole_cards_key(snapshot.hero_hole_cards)
    if key in PLAYABLE or key in PREMIUM_PAIRS or key in AK_HANDS:
        return None
    if not sb_limped_complete_call_shape(key):
        return None
    if _facing_bet(snapshot):
        return Action(ActionKind.CALL, f"btn_limp_call_{key}")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"btn_limp_check_{key}")
    return None


def _bb_facing_min_open_spot(snapshot: HandSnapshot) -> bool:
    """BB facing a single 2bb min-open; larger opens and 3-bets stay on the old range."""
    if snapshot.street != "preflop" or not _facing_bet(snapshot):
        return False
    layout = _load_table_layout(snapshot)
    if not hero_is_big_blind_preflop(snapshot, layout):
        return False
    bb_size = hero_street_bet_amount(snapshot)
    if bb_size <= 0.05:
        bb_size = infer_bb_size(snapshot)
    if bb_size <= 0.05:
        return False
    max_villain = 0.0
    raise_tiers = 0
    seen: set[float] = set()
    for s in snapshot.seats.values():
        if not s.occupied or s.folded or s.is_hero:
            continue
        b = s.street_bet or 0.0
        max_villain = max(max_villain, b)
        if b > bb_size + 0.03:
            rounded = round(b, 2)
            if rounded not in seen:
                seen.add(rounded)
                raise_tiers += 1
    if max_villain <= bb_size + 0.03:
        return False
    if raise_tiers >= 2:
        return False
    return max_villain <= bb_size * 2.0 + 0.08


def _decide_bb_min_open_call(snapshot: HandSnapshot) -> Action | None:
    if not _bb_facing_min_open_spot(snapshot):
        return None
    key = hole_cards_key(snapshot.hero_hole_cards)
    if key in AK_HANDS or key in PREMIUM_PAIRS or key in AQO_HANDS:
        return None
    if not bb_min_open_call_shape(key):
        return None
    return Action(ActionKind.CALL, f"bb_min_open_call_{key}")


def _decide_passive_speculative_preflop(
    snapshot: HandSnapshot,
    *,
    call_ok,
    prefix: str,
    facing_raise_call_reason: str | None = None,
) -> Action:
    """Limp/check/call only; never open or 3-bet (set-mine / connector lines)."""
    key = hole_cards_key(snapshot.hero_hole_cards)
    bb_size = _preflop_bb_size(snapshot)
    raise_live = voluntary_raise_present(snapshot, bb_size=bb_size)
    facing = _facing_bet(snapshot)
    call_vs_raise = facing_raise_call_reason or f"{prefix}_call_spec_odds"

    if facing and raise_live:
        jam = _preflop_short_jam_call_fold(snapshot, key)
        if jam is not None:
            return jam
        if call_ok(snapshot):
            return Action(ActionKind.CALL, call_vs_raise)
        return Action(ActionKind.FOLD, f"{prefix}_fold_bad_odds")

    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"{prefix}_limp_check")
    to_call = snapshot.to_call or 0.0
    if to_call > 0.01 and call_ok(snapshot):
        return Action(ActionKind.CALL, f"{prefix}_limp_call")
    if to_call > 0.01:
        return Action(ActionKind.FOLD, f"{prefix}_limp_fold_odds")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"{prefix}_free_check")
    return Action(ActionKind.FOLD, f"{prefix}_no_open")


def _decide_small_pair_preflop(snapshot: HandSnapshot) -> Action:
    return _decide_passive_speculative_preflop(
        snapshot,
        call_ok=small_pair_preflop_call_ok,
        prefix="small_pair",
        facing_raise_call_reason="small_pair_call_set_odds",
    )


def _decide_suited_connector_preflop(snapshot: HandSnapshot) -> Action:
    return _decide_passive_speculative_preflop(
        snapshot,
        call_ok=suited_connector_preflop_call_ok,
        prefix="suited_connector",
    )


def _spec_sf_call_down(snapshot: HandSnapshot, hole: list[str], board: list[str]) -> Action:
    tier = hero_flush_blocker_tier(hole_cards=hole, board_cards=board)
    if _facing_bet(snapshot):
        river_after_lead = (
            snapshot.street == "river"
            and tier == "ace"
            and (snapshot.hero_street_bet or 0.0) > 0.05
        )
        if river_after_lead:
            rr = _spec_sf_river_ace_facing_reraise(snapshot)
            if rr is not None:
                return rr
        if _hero_committing_call(snapshot):
            return _spec_call_all_in(snapshot, "spec_sf_call_shove")
        if not _bet_lt_full_pot(snapshot):
            return Action(ActionKind.FOLD, "spec_sf_fold_overbet")
        return _spec_call_all_in(snapshot, "spec_sf_call_lt_pot")

    if (
        snapshot.street == "river"
        and tier == "ace"
        and _hero_last_to_act(snapshot)
    ):
        return _bet_or_check(snapshot, 50, "spec_sf_ace_river_lead_half")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, "spec_sf_check_down")
    return Action(ActionKind.FOLD, "spec_sf_fold")


def _spec_k_four_flush(snapshot: HandSnapshot) -> Action:
    if _facing_bet(snapshot):
        return _spec_k_facing_bet(snapshot, prefix="spec_k_4fl")
    if snapshot.street == "turn" and _can_check(snapshot):
        return Action(ActionKind.CHECK, "spec_k_4fl_turn_check_back")
    if (
        snapshot.street == "river"
        and _hero_last_to_act(snapshot)
        and (_can_bet(snapshot) or _can_check(snapshot))
    ):
        return _bet_or_check(snapshot, 50, "spec_k_4fl_river_lead_half")
    if _facing_villain_raise_over_hero(snapshot):
        return _spec_k_facing_raise_over_hero(snapshot, prefix="spec_k_4fl")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, "spec_k_4fl_check")
    return Action(ActionKind.FOLD, "spec_k_4fl_fold")


def _spec_ace_four_flush(snapshot: HandSnapshot) -> Action:
    if _facing_bet(snapshot):
        return _spec_ace_reraise_or_call_shove(snapshot, prefix="spec_ace_4fl")
    if _can_check(snapshot):
        return _bet_or_check(snapshot, 50, "spec_ace_4fl_bet_half")
    return Action(ActionKind.FOLD, "spec_ace_4fl_fold")


def _spec_flush_value_flop(
    snapshot: HandSnapshot,
    *,
    pfr_in_front: bool,
    hole: list[str],
    board: list[str],
) -> Action:
    xr = _spec_flush_facing_raise_over_bet(snapshot, hole, board)
    if xr is not None:
        return xr
    if _facing_villain_raise_over_hero(snapshot):
        tier = hero_flush_blocker_tier(hole_cards=hole, board_cards=board)
        if tier == "king":
            return _spec_k_facing_raise_over_hero(snapshot, prefix="spec_flush_k")
        if tier == "ace":
            return _spec_ace_reraise_or_call_shove(snapshot, prefix="spec_flush_xr")
    if _facing_bet(snapshot):
        return _raise_or_call(snapshot, 50, "spec_flush_flop_raise_vs_bet")
    if pfr_in_front and _spec_pfr_checked_to_hero(snapshot):
        return _bet_or_check(snapshot, 50, "spec_flush_flop_bet_pfr_checked")
    if _spec_check_behind_pfr(snapshot):
        return Action(ActionKind.CHECK, "spec_flush_flop_check_behind")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, "spec_flush_flop_check")
    return Action(ActionKind.CHECK, "spec_flush_flop_check")


def _spec_flush_value_turn_river(
    snapshot: HandSnapshot,
    *,
    pfr_in_front: bool,
    hole: list[str],
    board: list[str],
) -> Action:
    xr = _spec_flush_facing_raise_over_bet(snapshot, hole, board)
    if xr is not None:
        return xr
    pot = _pot(snapshot)
    stack = _hero_stack(snapshot)
    if snapshot.street == "turn":
        turn_lead = _made_hand_turn_lead_pct(snapshot)
        if stack <= pot + 0.05:
            return _raise_or_call(snapshot, 100, "spec_flush_turn_jam")
        if pfr_in_front:
            return _bet_or_check(snapshot, turn_lead, "spec_flush_turn_bet_pfr")
        return _bet_or_check(snapshot, turn_lead, "spec_flush_turn_bet")
    if snapshot.street == "river":
        if _facing_villain_raise_over_hero(snapshot):
            tier = hero_flush_blocker_tier(hole_cards=hole, board_cards=board)
            if tier == "king":
                return _spec_k_facing_raise_over_hero(
                    snapshot, prefix="spec_flush_k_river"
                )
            if tier == "ace":
                return _spec_ace_reraise_or_call_shove(snapshot, prefix="spec_flush_river_xr")
        if _facing_bet(snapshot):
            return _raise_or_call(snapshot, 100, "spec_flush_river_raise")
        return _bet_or_check(snapshot, 75, "spec_flush_river_bet")
    return _spec_flush_value_flop(
        snapshot, pfr_in_front=pfr_in_front, hole=hole, board=board
    )


def _spec_flush_value_line(snapshot: HandSnapshot, hole: list[str], board: list[str]) -> Action:
    pfr_in_front = _spec_pfr_aggressing(snapshot)
    if snapshot.street == "flop":
        return _spec_flush_value_flop(
            snapshot, pfr_in_front=pfr_in_front, hole=hole, board=board
        )
    return _spec_flush_value_turn_river(
        snapshot, pfr_in_front=pfr_in_front, hole=hole, board=board
    )


def _spec_straight_scary_board(board: list[str]) -> bool:
    return four_to_flush(board) or board_double_paired(board)


def _spec_straight_value_line(snapshot: HandSnapshot) -> Action:
    if _facing_villain_raise_over_hero(snapshot):
        return _raise_or_call(snapshot, 100, "spec_straight_4bet")
    if _facing_bet(snapshot):
        return _raise_or_call(snapshot, 50, "spec_straight_raise_vs_bet")
    return _bet_or_check(snapshot, 50, "spec_straight_lead_half")


def _decide_spec_made_straight(snapshot: HandSnapshot) -> Action:
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if not has_made_straight(hole_cards=hole, board_cards=board):
        return Action(ActionKind.FOLD, "spec_straight_not_made")
    if _spec_four_straight_board_without_top(hole, board):
        return _checkdown_action(snapshot, prefix="spec_straight_4board_no_top")
    if _spec_straight_scary_board(board):
        return _checkdown_action(snapshot, prefix="spec_straight_scary")
    return _spec_straight_value_line(snapshot)


def _decide_spec_made_flush(snapshot: HandSnapshot) -> Action:
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards

    if four_to_straight_flush(board):
        return _spec_sf_call_down(snapshot, hole, board)

    if board_double_paired(board):
        dp = _decide_board_trips_and_dp_boat(snapshot)
        if dp is not None:
            return dp
        return _checkdown_action(snapshot, prefix="spec_flush_double_pair")

    if _four_flush_hero_suit(hole, board):
        tier = hero_flush_blocker_tier(hole_cards=hole, board_cards=board)
        if tier == "low":
            return _checkdown_action(snapshot, prefix="spec_flush_4fl_low")
        if tier == "king":
            return _spec_k_four_flush(snapshot)
        if tier == "ace":
            return _spec_ace_four_flush(snapshot)

    return _spec_flush_value_line(snapshot, hole, board)


def _decide_spec_combo_draw_line(
    snapshot: HandSnapshot, *, prefix: str = "spec"
) -> Action | None:
    """Flush/straight/gutshot draws with implied-odds calls — shared by connectors + defended specs."""
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if speculative_combo_draw_outs(hole_cards=hole, board_cards=board) <= 0:
        return None
    if _facing_bet(snapshot):
        if speculative_spec_draw_call_ok(snapshot):
            return Action(ActionKind.CALL, f"{prefix}_draw_call_implied")
        return Action(ActionKind.FOLD, f"{prefix}_draw_fold_odds")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, f"{prefix}_draw_check")
    return Action(ActionKind.FOLD, f"{prefix}_draw_fold")


def _board_top_rank(board: list[str]) -> int | None:
    ranks = [card_rank(c) for c in board]
    ranks = [r for r in ranks if r is not None]
    return max(ranks) if ranks else None


def _hero_top_pair_kicker(snapshot: HandSnapshot) -> int | None:
    """Kicker when one hole card pairs the highest board rank. Sets and two pair stay out."""
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if pocket_pair_rank(hole) is not None:
        return None
    if has_set_on_board(hole_cards=hole, board_cards=board):
        return None
    if hero_two_pair_both_hole_cards(hole_cards=hole, board_cards=board):
        return None
    if has_made_straight(hole_cards=hole, board_cards=board):
        return None
    if has_made_flush(hole_cards=hole, board_cards=board):
        return None
    top = _board_top_rank(board)
    if top is None:
        return None
    hole_ranks = [card_rank(c) for c in hole]
    if top not in hole_ranks:
        return None
    kickers = [r for r in hole_ranks if r is not None and r != top]
    if len(kickers) != 1:
        return None
    return kickers[0]


def _top_pair_fourth_kicker_or_better(snapshot: HandSnapshot) -> bool:
    """A/K/Q/J kicker on a ten: JT on 24T yes, T8 on 358 no."""
    pair_kicker = _hero_top_pair_kicker(snapshot)
    if pair_kicker is None:
        return False
    top = _board_top_rank(snapshot.board_cards)
    if top is None:
        return False
    better = [r for r in range(14, 1, -1) if r != top]
    if len(better) < 4:
        return True
    return pair_kicker >= better[3]


def _top_pair_scary_board(snapshot: HandSnapshot) -> bool:
    board = snapshot.board_cards
    return four_to_flush(board) or four_to_straight(board)


def _top_pair_small_jam_call(snapshot: HandSnapshot) -> bool:
    """Heads-up: call a small jam over our bet, e.g. 15 over 10."""
    if not _postflop_heads_up_in_hand(snapshot):
        return False
    hb = snapshot.hero_street_bet or 0.0
    if hb <= 0.05:
        return False
    vmax = _villain_max_street_bet(snapshot)
    return vmax <= 1.5 * hb + 0.05


def _decide_limped_top_pair(snapshot: HandSnapshot) -> Action | None:
    """Limped-pot top pair: half-pot value with a J+ kicker; tight calls facing bets."""
    if snapshot.street == "preflop" or not _limped_preflop_pot(snapshot):
        return None
    if _hero_top_pair_kicker(snapshot) is None:
        return None

    prefix = "limped_top_pair"
    players = _players_still_in(snapshot)
    street = snapshot.street
    strong = _top_pair_fourth_kicker_or_better(snapshot)

    if _facing_bet(snapshot):
        if _facing_villain_raise_over_hero(snapshot):
            if _top_pair_small_jam_call(snapshot):
                return Action(ActionKind.CALL, f"{prefix}_call_small_jam")
            return Action(ActionKind.FOLD, f"{prefix}_fold_raise")
        if street in ("turn", "river"):
            return Action(ActionKind.FOLD, f"{prefix}_{street}_fold_bet")
        if players >= 4:
            return Action(ActionKind.FOLD, f"{prefix}_flop_fold_multiway")
        if _bet_lte_half_pot(snapshot):
            return Action(ActionKind.CALL, f"{prefix}_flop_call_half")
        return Action(ActionKind.FOLD, f"{prefix}_flop_fold_over_half")

    if street == "river":
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, f"{prefix}_river_check")
        return Action(ActionKind.FOLD, f"{prefix}_river_fold")

    if street == "turn":
        if players >= 4 or _top_pair_scary_board(snapshot) or not strong:
            if _can_check(snapshot):
                return Action(ActionKind.CHECK, f"{prefix}_turn_check")
            return Action(ActionKind.FOLD, f"{prefix}_turn_fold")
        return _bet_or_check(snapshot, 50, f"{prefix}_turn_bet_half")

    if street == "flop" and strong:
        return _bet_or_check(snapshot, 50, f"{prefix}_flop_bet_half")
    return None


def _decide_suited_connector_postflop(snapshot: HandSnapshot) -> Action:
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    dp = _decide_board_trips_and_dp_boat(snapshot)
    if dp is not None:
        return dp

    if has_made_flush(hole_cards=hole, board_cards=board):
        return _decide_spec_made_flush(snapshot)

    if has_made_straight(hole_cards=hole, board_cards=board):
        return _decide_spec_made_straight(snapshot)

    two_pair = _decide_hero_two_pair(snapshot)
    if two_pair is not None:
        return two_pair

    top_pair = _decide_limped_top_pair(snapshot)
    if top_pair is not None:
        return top_pair

    if _spec_four_straight_board_without_top(hole, board):
        return _checkdown_action(snapshot, prefix="spec_straight_4board_no_top")

    draw = _decide_spec_combo_draw_line(snapshot, prefix="spec")
    if draw is not None:
        return draw

    if _facing_bet(snapshot):
        return Action(ActionKind.FOLD, "spec_no_draw_fold")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, "spec_no_draw_check")
    return Action(ActionKind.FOLD, "spec_no_draw_fold")


def _villain_seat_all_in(seat: SeatSnapshot) -> bool:
    if not seat.occupied or seat.folded or seat.is_hero:
        return False
    bet = seat.street_bet or 0.0
    stack = seat.stack or 0.0
    return bet > 0.05 and stack <= 0.05


def _hero_preflop_wager(snapshot: HandSnapshot) -> float:
    hb = snapshot.hero_street_bet or 0.0
    if hb > 0.05:
        return hb
    hero_seat = next((s for s in snapshot.seats.values() if s.is_hero), None)
    if hero_seat is None:
        return 0.0
    return hero_seat.street_bet or 0.0


def _preflop_short_jam_amount(snapshot: HandSnapshot) -> float | None:
    """Largest street wager from a villain who is all-in preflop."""
    jam = 0.0
    found = False
    for s in snapshot.seats.values():
        if not _villain_seat_all_in(s):
            continue
        found = True
        jam = max(jam, s.street_bet or 0.0)
    return jam if found else None


def _preflop_reopen_shove_over_hero_raise(snapshot: HandSnapshot) -> bool:
    """Micro all-in over our open (e.g. 3bb open → 4bb shove) reopens — not a set-mine jam."""
    if snapshot.street != "preflop":
        return False
    committed = _hero_preflop_wager(snapshot)
    bb = _preflop_bb_size(snapshot)
    if committed <= bb * 1.8 + 0.05:
        return False
    jam = _preflop_short_jam_amount(snapshot)
    if jam is None or jam <= committed + 0.05:
        return False
    extra = jam - committed
    return extra <= bb * 2.0 + 0.05


def _preflop_two_plus_villains_at_max_bet(snapshot: HandSnapshot) -> bool:
    """Jam plus cold call (or two matching wagers) at the current high bet."""
    vmax = _villain_max_street_bet(snapshot)
    if vmax <= 0.05:
        return False
    n = sum(
        1
        for s in snapshot.seats.values()
        if s.occupied
        and not s.folded
        and not s.is_hero
        and (s.street_bet or 0.0) >= vmax - 0.03
    )
    return n >= 2


def _preflop_live_raise_over_short_jam(snapshot: HandSnapshot) -> bool:
    """Villain with chips behind re-raised above the all-in amount."""
    jam = _preflop_short_jam_amount(snapshot)
    if jam is None:
        return False
    for s in snapshot.seats.values():
        if not s.occupied or s.folded or s.is_hero:
            continue
        bet = s.street_bet or 0.0
        stack = s.stack or 0.0
        if stack > 0.05 and bet > jam + 0.05:
            return True
    return False


def _facing_cheap_preflop_short_jam(snapshot: HandSnapshot) -> bool:
    if snapshot.street != "preflop" or not _facing_bet(snapshot):
        return False
    if _preflop_reopen_shove_over_hero_raise(snapshot):
        return False
    if _preflop_live_raise_over_short_jam(snapshot):
        return False
    if _preflop_short_jam_amount(snapshot) is None:
        return False
    committed = snapshot.hero_street_bet or 0.0
    if committed <= 0.05:
        return False
    to_call = snapshot.to_call or 0.0
    if to_call <= 0.05:
        return False
    return to_call <= SHORT_JAM_MAX_COMMIT_MULTIPLIER * committed + 0.05


def _preflop_short_jam_call_fold(
    snapshot: HandSnapshot,
    key: str | None,
) -> Action | None:
    if not _facing_cheap_preflop_short_jam(snapshot):
        return None
    if key is not None and key in SHORT_JAM_PREFLOP_CALL:
        return Action(ActionKind.CALL, "preflop_short_jam_call")
    return Action(ActionKind.FOLD, "preflop_short_jam_fold")


def _hero_facing_preflop_reraise(snapshot: HandSnapshot, *, bb_size: float) -> bool:
    """True when hero already put in a raise and faces a larger raise (3bet+)."""
    if facing_3bet_after_hero_open(snapshot, bb_size=bb_size):
        return True
    if not voluntary_raise_present(snapshot, bb_size=bb_size):
        return False
    hero_seat = next((s for s in snapshot.seats.values() if s.is_hero), None)
    if hero_seat is None:
        return False
    hb = hero_seat.street_bet or 0.0
    if hb <= bb_size + 0.02:
        return False
    villain_max = 0.0
    for s in snapshot.seats.values():
        if not s.occupied or s.folded or s.is_hero:
            continue
        villain_max = max(villain_max, s.street_bet or 0.0)
    return villain_max > hb + 0.02


def _premium_stackoff_preflop(snapshot: HandSnapshot, *, key: str | None) -> bool:
    return key is not None and (
        key in pairs_at_least("Q")
        or key in {"AKs", "AKo"}
    )


def _pairs_ak_facing_4bet_plus(snapshot: HandSnapshot, *, bb_size: float) -> bool:
    if preflop_facing_4bet_plus(snapshot, bb_size=bb_size):
        return True
    hero_seat = next((s for s in snapshot.seats.values() if s.is_hero), None)
    if hero_seat is None:
        return False
    hb = hero_seat.street_bet or 0.0
    if hb <= bb_size * 2.5 + 0.05:
        return False
    villain_max = 0.0
    for s in snapshot.seats.values():
        if not s.occupied or s.folded or s.is_hero:
            continue
        villain_max = max(villain_max, s.street_bet or 0.0)
    return villain_max > hb + bb_size * 0.9


def _pairs_ak_stackoff_raise_pct(key: str | None) -> int:
    """QQ+ re-raise at 100% pot; AK at 75%."""
    if key is not None and key in pairs_at_least("Q"):
        return 100
    return 75


def _pairs_ak_war_raise_pct(
    key: str | None, snapshot: HandSnapshot
) -> int:
    """AK goes 100% when a cold caller joins the max wager (jam + flat)."""
    base = _pairs_ak_stackoff_raise_pct(key)
    if key in AK_HANDS and _preflop_two_plus_villains_at_max_bet(snapshot):
        return 100
    return base


def _hero_cold_preflop(snapshot: HandSnapshot, *, bb_size: float) -> bool:
    """Hero has not raised yet: blinds or a limp only."""
    return _hero_preflop_wager(snapshot) <= bb_size + 0.05


def _preflop_4bet_range(key: str | None) -> bool:
    """Normal 4-bet range: QQ+ and AK, same hands we 3-bet vs an open."""
    return key is not None and (key in PREMIUM_PAIRS or key in AK_HANDS)


def _cold_facing_3bet_or_4bet(
    snapshot: HandSnapshot, *, bb_size: float
) -> str | None:
    """'3bet' or '4bet' when a re-raise happens before hero raises; else None."""
    if snapshot.street != "preflop" or not _facing_bet(snapshot):
        return None
    if not voluntary_raise_present(snapshot, bb_size=bb_size):
        return None
    if not _hero_cold_preflop(snapshot, bb_size=bb_size):
        return None
    tiers = preflop_raise_tiers(snapshot, bb_size=bb_size)
    # After the opener 4-bets, the open size is gone; the leftover low tier is the 3-bet.
    four_bet_low_tier = bool(tiers) and min(tiers) > bb_size * 6.0 + 0.05
    if (
        len(tiers) >= 3
        or preflop_facing_4bet_plus(snapshot, bb_size=bb_size)
        or (len(tiers) >= 2 and four_bet_low_tier)
    ):
        return "4bet"
    if len(tiers) >= 2:
        return "3bet"
    return None


def _decide_cold_3bet_4bet_preflop(snapshot: HandSnapshot) -> Action | None:
    """Cold 3-bet: call pairs with odds, 4-bet QQ+/AK. Cold 4-bet: pairs need odds."""
    bb_size = _preflop_bb_size(snapshot)
    spot = _cold_facing_3bet_or_4bet(snapshot, bb_size=bb_size)
    if spot is None:
        return None
    key = hole_cards_key(snapshot.hero_hole_cards)
    pair = pocket_pair_rank(snapshot.hero_hole_cards) is not None

    if spot == "4bet":
        if _preflop_4bet_range(key):
            return None
        if pair and small_pair_preflop_call_ok(snapshot):
            return Action(ActionKind.CALL, f"cold_4bet_call_pair_odds_{key}")
        if pair:
            return Action(ActionKind.FOLD, f"cold_4bet_fold_pair_odds_{key}")
        return Action(ActionKind.FOLD, f"cold_4bet_fold_{key or 'xx'}")

    if _preflop_4bet_range(key):
        pct = 100 if key in PREMIUM_PAIRS else 75
        return _raise_or_call(snapshot, pct, f"cold_3bet_4bet_{key}")
    if pair and small_pair_preflop_call_ok(snapshot):
        return Action(ActionKind.CALL, f"cold_3bet_call_pair_odds_{key}")
    if pair:
        return Action(ActionKind.FOLD, f"cold_3bet_fold_pair_odds_{key}")
    return Action(ActionKind.FOLD, f"cold_3bet_fold_{key or 'xx'}")


def _decide_premium_ak_preflop(
    snapshot: HandSnapshot,
    bucket: HandBucket,
) -> Action:
    """QQ+/AK preflop wars; QQ+ at 100% pot, AK at 75%."""
    key = hole_cards_key(snapshot.hero_hole_cards)
    bb_size = _preflop_bb_size(snapshot)
    if _premium_stackoff_preflop(snapshot, key=key):
        war_pct = _pairs_ak_war_raise_pct(key, snapshot)
        hb = _hero_preflop_wager(snapshot)
        if (
            hb > bb_size + 0.05
            and _facing_bet(snapshot)
            and (
                _preflop_reopen_shove_over_hero_raise(snapshot)
                or _preflop_two_plus_villains_at_max_bet(snapshot)
            )
        ):
            return _raise_or_call(
                snapshot,
                war_pct,
                f"pairs_ak_raise_vs_reopen_preflop_{key}",
            )
        if _pairs_ak_facing_4bet_plus(snapshot, bb_size=bb_size):
            return _raise_or_call(
                snapshot, war_pct, f"pairs_ak_jam_vs_4bet_{key}"
            )
        if (
            not preflop_facing_4bet_plus(snapshot, bb_size=bb_size)
            and _hero_facing_preflop_reraise(snapshot, bb_size=bb_size)
        ):
            return _raise_or_call(
                snapshot, war_pct, f"pairs_ak_jam_vs_3bet_{key}"
            )
        hero_seat = next((s for s in snapshot.seats.values() if s.is_hero), None)
        hb = (hero_seat.street_bet or 0.0) if hero_seat else 0.0
        if (
            _facing_bet(snapshot)
            and hb > bb_size * 2 + 0.05
            and _villain_max_street_bet(snapshot) > hb + 0.02
        ):
            return _raise_or_call(
                snapshot, war_pct, f"pairs_ak_jam_vs_reraise_{key}"
            )
    if bucket == HandBucket.AK and key in AK_HANDS and voluntary_raise_present(
        snapshot, bb_size=bb_size
    ) and _facing_bet(snapshot):
        hero_seat = next((s for s in snapshot.seats.values() if s.is_hero), None)
        hb = (hero_seat.street_bet or 0.0) if hero_seat else 0.0
        if hb <= bb_size * 2 + 0.05:
            open_sz = preflop_open_bet_size(snapshot, bb_size=bb_size)
            open_to_bb = (
                (open_sz / bb_size) if open_sz is not None and bb_size > 0 else None
            )
            if open_to_bb is not None and open_to_bb > SIMPLE_HUGE_OPEN_MIN_BB + 0.05:
                return _raise_or_call(
                    snapshot,
                    _pairs_ak_stackoff_raise_pct(key),
                    f"pairs_ak_jam_vs_huge_open_{key}",
                )
            return _simple_three_bet(
                snapshot,
                bb_size=bb_size,
                reason=f"pairs_ak_3bet_vs_open_{key}",
            )
    jam = _preflop_short_jam_call_fold(snapshot, key)
    if jam is not None:
        return jam
    return decide_simple_8max_preflop(snapshot)


def bb_limped_spec_shape(hole_cards: list[str]) -> bool:
    """BB defend: suited and/or two ranks that can build a 5-card straight."""
    if hero_suited_suit(hole_cards):
        return True
    if len(hole_cards) != 2:
        return False
    r1, r2 = card_rank(hole_cards[0]), card_rank(hole_cards[1])
    if r1 is None or r2 is None or r1 == r2:
        return False
    lo, hi = min(r1, r2), max(r1, r2)
    if hi - lo <= 4:
        return True
    return hi == 14 and lo <= 5


def _hero_bb_limped_spec_line(snapshot: HandSnapshot) -> bool:
    return snapshot.hero_bb_limped_pot and bb_limped_spec_shape(
        snapshot.hero_hole_cards
    )


def _hero_defended_from_big_blind(snapshot: HandSnapshot) -> bool:
    """Out-of-range hand that reached postflop after defending the big blind."""
    if snapshot.board_card_count < 3 and not snapshot.hero_saw_flop:
        return False
    if snapshot.hero_defended_as_bb or snapshot.hero_bb_limped_pot:
        return True
    layout = _load_table_layout(snapshot)
    return hero_position_8max_with_fallback(snapshot, layout) == "BB"


def _decide_out_of_range_postflop(snapshot: HandSnapshot) -> Action | None:
    """Made hand in a hand we did not open with — before pairs_ak_fold_out."""
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    dp = _decide_board_trips_and_dp_boat(snapshot)
    if dp is not None:
        return dp
    two_pair = _decide_hero_two_pair(snapshot)
    if two_pair is not None:
        return two_pair
    if has_made_straight(hole_cards=hole, board_cards=board):
        return _decide_spec_made_straight(snapshot)
    if has_made_flush(hole_cards=hole, board_cards=board):
        return _decide_spec_made_flush(snapshot)
    top_pair = _decide_limped_top_pair(snapshot)
    if top_pair is not None:
        return top_pair
    if _hero_bb_limped_spec_line(snapshot):
        return _decide_suited_connector_postflop(snapshot)
    if _hero_defended_from_big_blind(snapshot):
        if (
            bb_limped_spec_shape(snapshot.hero_hole_cards)
            or speculative_combo_draw_outs(hole_cards=hole, board_cards=board) > 0
        ):
            return _decide_suited_connector_postflop(snapshot)
    draw = _decide_spec_combo_draw_line(snapshot, prefix="pairs_ak_defended")
    if draw is not None:
        return draw
    return None


def _hero_checked_this_street(snapshot: HandSnapshot) -> bool:
    return bool(snapshot.hero_checked or snapshot.hero_checked_this_street)


def _hero_stronger_than_two_pair(snapshot: HandSnapshot) -> bool:
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if has_full_house_or_better(hole_cards=hole, board_cards=board):
        return True
    if has_made_flush(hole_cards=hole, board_cards=board):
        return True
    if has_made_straight(hole_cards=hole, board_cards=board):
        return True
    if has_set_on_board(hole_cards=hole, board_cards=board):
        return True
    return hero_one_card_board_trips(hole_cards=hole, board_cards=board) is not None


def _cap_river_check_call_at_75_pot(snapshot: HandSnapshot, action: Action) -> Action:
    """After a river check, two pair and weaker fold to any size above 75% pot."""
    if action.kind != ActionKind.CALL:
        return action
    if snapshot.street != "river":
        return action
    if not _facing_bet(snapshot):
        return action
    if not _hero_checked_this_street(snapshot):
        return action
    if _hero_stronger_than_two_pair(snapshot):
        return action
    if _bet_lte_75_pot(snapshot):
        return action
    return Action(ActionKind.FOLD, "river_check_fold_over_75")


def _prior_street_checked_through(snapshot: HandSnapshot) -> bool:
    if snapshot.street == "turn":
        return snapshot.premium_top_set_flop_line == "check_check"
    if snapshot.street == "river":
        return bool(snapshot.turn_street_check_through)
    return False


def _facing_half_pot_probe(snapshot: HandSnapshot) -> HandSnapshot:
    """Same hand, facing a half-pot bet, to see if the line is check-call / check-raise."""
    pot = max(_pot(snapshot), 0.5)
    half = max(round(pot * 0.5, 2), 0.5)
    seats = dict(snapshot.seats)
    for anc, seat in list(seats.items()):
        if seat.is_hero:
            seats[anc] = replace(seat, street_bet=0.0)
    villain_anchor = next(
        (
            anc
            for anc, seat in seats.items()
            if seat.occupied and not seat.is_hero and not seat.folded
        ),
        None,
    )
    if villain_anchor is None:
        villain_anchor = "9"
        seats[villain_anchor] = SeatSnapshot(
            anchor=villain_anchor,
            occupied=True,
            stack=100.0,
            street_bet=half,
            is_hero=False,
        )
    else:
        villain = seats[villain_anchor]
        seats[villain_anchor] = replace(
            villain, street_bet=half, folded=False, occupied=True
        )
    return replace(
        snapshot,
        seats=seats,
        pot=pot,
        to_call=half,
        opponent_bet=half,
        hero_street_bet=0.0,
        check_call_mode="call",
        action_labels=["FOLD", "CALL", "RAISE"],
        hero_to_act=True,
        hero_checked=False,
        hero_checked_this_street=False,
        opponent_checked=False,
    )


def _hero_has_made_hand(snapshot: HandSnapshot) -> bool:
    """Pair or better using a hole card. Draws alone are not made hands."""
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if hero_pair_rank(hole_cards=hole, board_cards=board) is not None:
        return True
    if has_set_on_board(hole_cards=hole, board_cards=board):
        return True
    if hero_one_card_board_trips(hole_cards=hole, board_cards=board) is not None:
        return True
    if has_full_house_or_better(hole_cards=hole, board_cards=board):
        return True
    if has_made_straight(hole_cards=hole, board_cards=board):
        return True
    return has_made_flush(hole_cards=hole, board_cards=board)


def _bet_after_checked_through(snapshot: HandSnapshot, action: Action) -> Action:
    """After a check-call / check-raise street checks through, lead the next street."""
    if action.kind != ActionKind.CHECK:
        return action
    if snapshot.street not in ("turn", "river"):
        return action
    if not _prior_street_checked_through(snapshot):
        return action
    if _facing_bet(snapshot):
        return action
    if not (_can_bet(snapshot) or _can_raise(snapshot)):
        return action
    if not _hero_has_made_hand(snapshot):
        return action
    # Turn one-card straights stay on the check-call line even if the flop checked through.
    if action.reason == "one_card_straight_turn_check":
        return action
    if action.reason.startswith("aqo_3bet_q_"):
        return action
    # Second-pair AQ is check-fold, not a lead.
    if action.reason.startswith("aqo_passive_"):
        return action
    probe = _decide_pairs_ak_strategy(_facing_half_pot_probe(snapshot))
    if probe.kind not in (ActionKind.CALL, ActionKind.RAISE):
        return action
    if probe.kind == ActionKind.RAISE and probe.raise_pot_percent:
        pct = int(probe.raise_pot_percent)
    elif probe.kind == ActionKind.RAISE:
        pct = 75
    else:
        pct = 50
    return _bet_or_check(
        snapshot, pct, f"delay_lead_{snapshot.street}_bet_{pct}"
    )


AQ_DEEP_STACK_BB = 100.0


def _any_deep_stack(snapshot: HandSnapshot) -> bool:
    """Any live seat, hero included, deeper than AQ_DEEP_STACK_BB.

    Folded deep stacks do not count: once they are gone the hand is back to a
    100bb game. A table capped at 100bb never trips this at all.
    """
    bb = infer_bb_size(snapshot) or 1.0
    if bb <= 0.01:
        return False
    for seat in snapshot.seats.values():
        if not seat.occupied or seat.folded:
            continue
        if seat.stack is None:
            continue
        if seat.stack / bb > AQ_DEEP_STACK_BB + 0.05:
            return True
    return False


def _single_min_open(snapshot: HandSnapshot, bb: float) -> bool:
    """Exactly one raise, and it is a min open (<= 2bb)."""
    max_villain = 0.0
    raise_tiers = 0
    seen: set[float] = set()
    for seat in snapshot.seats.values():
        if not seat.occupied or seat.folded or seat.is_hero:
            continue
        bet = seat.street_bet or 0.0
        max_villain = max(max_villain, bet)
        if bet > bb + 0.03:
            rounded = round(bet, 2)
            if rounded not in seen:
                seen.add(rounded)
                raise_tiers += 1
    if max_villain <= bb + 0.03:
        return False
    if raise_tiers >= 2:
        return False
    return max_villain <= bb * 2.0 + 0.08


def _aq_seat_call_spot(snapshot: HandSnapshot) -> bool:
    """SB/BTN facing limps or a lone min open - the seat's cheap-call spot.

    AQ is not special here: these seats already flat the rest of the range, so
    the deep fold and the connector gate both stand down.
    """
    if snapshot.street != "preflop":
        return False
    if (snapshot.to_call or 0.0) <= 0.01:
        return False
    layout = _load_table_layout(snapshot)
    if hero_position_8max_with_fallback(snapshot, layout) not in ("SB", "BTN"):
        return False
    bb = infer_bb_size(snapshot) or 1.0
    if bb <= 0.01:
        return False
    if not voluntary_raise_present(snapshot, bb_size=bb):
        return count_limpers(snapshot, bb_size=bb) >= 1
    return _single_min_open(snapshot, bb)


def _aqo_bb_raise_over_limps(snapshot: HandSnapshot) -> bool:
    """BB with limpers and no raise: isolate instead of a free check."""
    layout = _load_table_layout(snapshot)
    if not hero_is_big_blind_preflop(snapshot, layout):
        return False
    bb = infer_bb_size(snapshot) or 1.0
    return count_limpers(snapshot, bb_size=bb) >= 1


def aq_preflop_override(snapshot: HandSnapshot) -> Action | None:
    """AQo open-folds deep; AQs takes the suited-connector call line."""
    if snapshot.street != "preflop":
        return None
    key = hole_cards_key(snapshot.hero_hole_cards)
    if key not in ("AQo", "AQs"):
        return None
    if _aq_seat_call_spot(snapshot) and _facing_bet(snapshot):
        return Action(ActionKind.CALL, f"{key.lower()}_seat_limp_call")
    if key == "AQo":
        if not _any_deep_stack(snapshot):
            return None
        if not _facing_bet(snapshot) and _aqo_bb_raise_over_limps(snapshot):
            return _open_raise(snapshot, "aqo_open_bb_isolate")
        if _facing_bet(snapshot):
            return Action(ActionKind.FOLD, "aqo_deep_fold")
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, "aqo_deep_check")
        return Action(ActionKind.FOLD, "aqo_deep_fold")
    if key == "AQs":
        if not _facing_bet(snapshot) and not _can_check(snapshot):
            return _open_raise(snapshot, "aqs_open_no_check")
        return _decide_passive_speculative_preflop(
            snapshot,
            call_ok=suited_connector_preflop_call_ok,
            prefix="aqs_connector",
        )
    return None


_last_partner_anchor: str | None = None


def _stamp_partner_anchor(snapshot: HandSnapshot) -> None:
    global _last_partner_anchor
    anchor = resolve_partner_anchor(snapshot)
    snapshot.partner_anchor = anchor
    if anchor != _last_partner_anchor:
        _last_partner_anchor = anchor
        print(f"Partner seat: {anchor or 'not seated'}")


def _flush_possible_on_board(board: list[str]) -> bool:
    """True when three or more of one suit are on the board."""
    suits = [c.strip()[-1:].lower() for c in board if c and len(c.strip()) >= 2]
    return any(suits.count(s) >= 3 for s in set(suits))


def _hero_nut_flush(hole: list[str], board: list[str]) -> bool:
    """Hero holds the ace of a suit with three or more of it on the board."""
    suits = [c.strip()[-1:].lower() for c in board if c and len(c.strip()) >= 2]
    for suit in set(suits):
        if suits.count(suit) < 3:
            continue
        mine = [c for c in hole if c.strip()[-1:].lower() == suit]
        if len(mine) == 2 and any(c.strip().lower().startswith("a") for c in mine):
            return True
    return False


def _decide_hero_nuts(snapshot: HandSnapshot) -> Action | None:
    """Never fold the nuts: nut straight or nut flush on an unpaired board."""
    if snapshot.street not in ("turn", "river"):
        return None
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if len(hole) < 2 or len(board) < 4:
        return None
    from src.poker.hand_eval import hero_nut_straight

    if board_has_paired_rank(board):
        return None
    unbeatable = False
    if hero_nut_straight(hole_cards=hole, board_cards=board) and not _flush_possible_on_board(board):
        unbeatable = True
    if _hero_nut_flush(hole, board):
        unbeatable = True
    if not unbeatable:
        return None
    if _facing_bet(snapshot):
        return Action(ActionKind.CALL, "hero_nuts_call")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, "hero_nuts_check")
    return Action(ActionKind.CALL, "hero_nuts_call")


def decide_pairs_ak_strategy(snapshot: HandSnapshot) -> Action:
    _stamp_partner_anchor(snapshot)
    action = _bet_after_checked_through(
        snapshot, _decide_pairs_ak_strategy(snapshot)
    )
    return _cap_river_check_call_at_75_pot(snapshot, action)


def _decide_pairs_ak_strategy(snapshot: HandSnapshot) -> Action:
    nuts = _decide_hero_nuts(snapshot)
    if nuts is not None:
        return nuts
    if not snapshot.hero_to_act:
        return Action(ActionKind.NONE, "waiting")

    if len(snapshot.hero_hole_cards) < 2:
        return Action(ActionKind.NONE, "unknown_hole_cards")

    aq = aq_preflop_override(snapshot)
    if aq is not None:
        return aq

    if snapshot.street != "preflop":
        nut_flush = decide_one_card_nut_flush(snapshot)
        if nut_flush is not None:
            return nut_flush
        three_flush = _decide_set_or_straight_three_flush(snapshot)
        if three_flush is not None:
            return three_flush
        paired_straight = _decide_river_two_card_straight_paired(snapshot)
        if paired_straight is not None:
            return paired_straight
        one_card_straight = _decide_one_card_straight(snapshot)
        if one_card_straight is not None:
            return one_card_straight
        turn_fd = _decide_turn_multiway_flush_draw(snapshot)
        if turn_fd is not None:
            return turn_fd

    bucket, key = classify_hand(snapshot.hero_hole_cards)
    if bucket == HandBucket.OUT:
        if snapshot.street != "preflop":
            oop = _decide_out_of_range_postflop(snapshot)
            if oop is not None:
                return oop
        if snapshot.street == "preflop":
            sb_complete = _decide_sb_limped_cheap_complete(snapshot)
            if sb_complete is not None:
                return sb_complete
            btn_limp = _decide_btn_limp_same_as_sb(snapshot)
            if btn_limp is not None:
                return btn_limp
            bb_min_open = _decide_bb_min_open_call(snapshot)
            if bb_min_open is not None:
                return bb_min_open
            if _facing_bet(snapshot):
                jam = _preflop_short_jam_call_fold(snapshot, key)
                if jam is not None:
                    return jam
                cold = _decide_cold_3bet_4bet_preflop(snapshot)
                if cold is not None:
                    return cold
                return Action(ActionKind.FOLD, "pairs_ak_fold_out_of_range")
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, "pairs_ak_check_out")
        return Action(ActionKind.FOLD, "pairs_ak_fold_out")

    if snapshot.street == "preflop":
        if qq_plays_as_small_pair(snapshot):
            return _decide_small_pair_preflop(snapshot)
        sb_complete = _decide_sb_limped_cheap_complete(snapshot)
        if sb_complete is not None:
            return sb_complete
        bb_min_open = _decide_bb_min_open_call(snapshot)
        if bb_min_open is not None:
            return bb_min_open
        cold = _decide_cold_3bet_4bet_preflop(snapshot)
        if cold is not None:
            return cold
        if bucket == HandBucket.SMALL_PAIR:
            return _decide_small_pair_preflop(snapshot)
        if bucket == HandBucket.SUITED_CONNECTOR:
            return _decide_suited_connector_preflop(snapshot)
        if bucket == HandBucket.AQO:
            return _decide_aqo_preflop(snapshot)
        return _decide_premium_ak_preflop(snapshot, bucket)

    if bucket == HandBucket.SUITED_CONNECTOR:
        return _decide_suited_connector_postflop(snapshot)
    if bucket == HandBucket.SMALL_PAIR:
        return _decide_small_pair_postflop(snapshot)
    if bucket == HandBucket.PREMIUM_PAIR:
        if qq_plays_as_small_pair(snapshot):
            return _decide_small_pair_postflop(snapshot)
        return _decide_premium_postflop(snapshot)
    if bucket == HandBucket.AQO:
        return _decide_aqo_postflop(snapshot)
    return _decide_ak_postflop(snapshot)
