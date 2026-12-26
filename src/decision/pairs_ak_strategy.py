"""22–JJ set-mine, 54s+ connectors + suited aces, QQ+/AK (premiums use simple_preflop)."""

from __future__ import annotations

from src.decision.action import Action, ActionKind
from src.decision.pair_strategy import _can_bet, _can_check, _can_raise, _facing_bet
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
    hero_weak_one_card_board_trips,
    has_made_flush,
    has_made_straight,
    river_boat_outs,
    speculative_combo_draw_outs,
    has_set_on_board,
    hero_flush_blocker_tier,
    hero_pair_rank,
    hero_suited_suit,
    hero_top_bottom_two_pair,
    hero_top_two_pair,
    hero_two_pair_both_hole_cards,
    pocket_pair_rank,
)
from src.poker.hole_cards import hole_cards_key
from src.poker.position_8max import (
    facing_3bet_after_hero_open,
    infer_bb_size,
    preflop_facing_4bet_plus,
    preflop_open_bet_size,
    voluntary_raise_present,
)
from src.strategy.simple_preflop_ranges import SIMPLE_HUGE_OPEN_MIN_BB
from src.poker.range_build import pairs_at_least
from src.state.hand_state import HandSnapshot
from src.strategy.pairs_ak_ranges import (
    AK_HANDS,
    SHORT_JAM_MAX_COMMIT_MULTIPLIER,
    SHORT_JAM_PREFLOP_CALL,
    SMALL_PAIR_CALL_MULTIPLIER,
    SUITED_CONNECTOR_CALL_MULTIPLIER,
    SPEC_DRAW_ODDS_STRICTNESS,
    HandBucket,
    classify_hand,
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
    """Pot + our call + all non-folded opponents' stacks (not only current bettors)."""
    return _pot(snapshot) + to_call + _sum_stacks_not_folded(snapshot)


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


def _spec_four_straight_board_without_top(
    hole: list[str], board: list[str]
) -> bool:
    return board_four_contiguous_straight(board) and not hero_holds_four_straight_top(
        hole, board
    )


def speculative_spec_draw_call_ok(snapshot: HandSnapshot) -> bool:
    """Flush, straight, or combo draw — 1.5× implied pool; combo uses all outs."""
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if _spec_four_straight_board_without_top(hole, board):
        return False
    outs = speculative_combo_draw_outs(hole_cards=hole, board_cards=board)
    if outs <= 0:
        return False
    n_board = len(board)
    if n_board == 3:
        cards_to_come = 2
    elif n_board == 4:
        cards_to_come = 1
    else:
        return False
    to_call = snapshot.to_call or 0.0
    if to_call <= 0.01:
        return True
    p = flush_draw_hit_probability(cards_to_come=cards_to_come, outs=outs)
    if p <= 0.0:
        return False
    pool = _implied_win_pool(snapshot, to_call)
    min_pool = (to_call / p) * SPEC_DRAW_ODDS_STRICTNESS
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
    return max((s.street_bet or 0.0) for s in snapshot.seats.values() if s.occupied)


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


def _bet_lte_third_pot(snapshot: HandSnapshot) -> bool:
    to_call = snapshot.to_call or 0.0
    pot = _pot(snapshot)
    if pot <= 0:
        return to_call <= 0.01
    return to_call <= pot / 3.0 + 0.05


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


def _spec_k_small_raise_over_hero_bet(snapshot: HandSnapshot) -> bool:
    """True when villain's total street wager is ≤1.25× hero's (e.g. 100 vs 125 call)."""
    hb = snapshot.hero_street_bet or 0.0
    if hb <= 0.05:
        return False
    vmax = _villain_max_street_bet(snapshot)
    return vmax <= 1.25 * hb + 0.05


def _spec_k_facing_raise_over_hero(snapshot: HandSnapshot, *, prefix: str) -> Action:
    if _spec_k_small_raise_over_hero_bet(snapshot):
        return _spec_call_all_in(snapshot, f"{prefix}_call_small_raise")
    return Action(ActionKind.FOLD, f"{prefix}_fold_raise")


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


def _two_pair_passive_line(snapshot: HandSnapshot) -> Action:
    """Check/call ≤half pot; fold to bigger bets or reraises; river half-pot if last to act."""
    prefix = "two_pair"
    if _facing_villain_raise_over_hero(snapshot):
        return Action(ActionKind.FOLD, f"{prefix}_fold_reraise")
    if _facing_bet(snapshot):
        hero_lead = snapshot.hero_street_bet or 0.0
        if snapshot.street == "river" and hero_lead > 0.05:
            return Action(ActionKind.FOLD, f"{prefix}_river_fold_vs_xr")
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


def _decide_board_trips_and_dp_boat(snapshot: HandSnapshot) -> Action | None:
    wt = _decide_weak_board_trips(snapshot)
    if wt is not None:
        return wt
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
    # 4-flush / 4-straight: check down; turn calls use set-mine implied odds to boat.
    if scary:
        return _checkdown_action(
            snapshot,
            prefix="two_pair_scary",
            turn_set_boat_odds=snapshot.street == "turn",
        )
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
    if _limped_preflop_pot(snapshot) and (
        _can_bet(snapshot) or _opponent_checked_to_hero(snapshot)
    ):
        return _bet_or_check(snapshot, 75, "set_flop_limped_bet")
    if pfr_in_front and _opponent_checked_to_hero(snapshot):
        return _bet_or_check(snapshot, 50, "set_flop_bet_pfr_checked")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, "set_flop_check_pfr_behind")
    return Action(ActionKind.CHECK, "set_flop_check_heuristic")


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


def _decide_small_pair_postflop(snapshot: HandSnapshot) -> Action:
    board = snapshot.board_cards
    dp = _decide_board_trips_and_dp_boat(snapshot)
    if dp is not None:
        return dp
    if not has_set_on_board(hole_cards=snapshot.hero_hole_cards, board_cards=board):
        if _facing_bet(snapshot):
            return Action(ActionKind.FOLD, "small_pair_no_set_fold")
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, "small_pair_no_set_check")
        return Action(ActionKind.FOLD, "small_pair_no_set_fold")

    pfr_in_front = _infer_pfr_in_front(snapshot)
    if snapshot.street == "flop":
        return _small_pair_set_flop(snapshot, pfr_in_front=pfr_in_front)
    return _small_pair_set_turn_river(snapshot, pfr_in_front=pfr_in_front)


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
    lead = 75 if _limped_preflop_pot(snapshot) else 33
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
        if _limped_preflop_pot(snapshot) and (
            _can_bet(snapshot) or _opponent_checked_to_hero(snapshot)
        ):
            return _bet_or_check(snapshot, 75, "premium_top_set_flop_limped_bet")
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

    return _value_line_action(snapshot, prefix="ak")


def _decide_passive_speculative_preflop(
    snapshot: HandSnapshot,
    *,
    call_ok,
    prefix: str,
    facing_raise_call_reason: str | None = None,
) -> Action:
    """Limp/check/call only; never open or 3-bet (set-mine / connector lines)."""
    key = hole_cards_key(snapshot.hero_hole_cards)
    bb_size = infer_bb_size(snapshot)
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
    pot = _pot(snapshot)
    stack = _hero_stack(snapshot)
    if snapshot.street == "turn":
        if stack <= pot + 0.05:
            return _raise_or_call(snapshot, 100, "spec_flush_turn_jam")
        if pfr_in_front:
            return _bet_or_check(snapshot, 75, "spec_flush_turn_bet_pfr")
        return _bet_or_check(snapshot, 75, "spec_flush_turn_bet")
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

    if _spec_four_straight_board_without_top(hole, board):
        return _checkdown_action(snapshot, prefix="spec_straight_4board_no_top")

    draw_outs = speculative_combo_draw_outs(hole_cards=hole, board_cards=board)
    if draw_outs > 0:
        if _facing_bet(snapshot):
            if speculative_spec_draw_call_ok(snapshot):
                return Action(ActionKind.CALL, "spec_draw_call_implied")
            return Action(ActionKind.FOLD, "spec_draw_fold_odds")
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, "spec_draw_check")
        return Action(ActionKind.FOLD, "spec_draw_fold")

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


def _decide_premium_ak_preflop(
    snapshot: HandSnapshot,
    bucket: HandBucket,
) -> Action:
    """QQ+/AK preflop wars; QQ+ at 100% pot, AK at 75%."""
    key = hole_cards_key(snapshot.hero_hole_cards)
    bb_size = infer_bb_size(snapshot)
    if _premium_stackoff_preflop(snapshot, key=key):
        war_pct = _pairs_ak_stackoff_raise_pct(key)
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


def decide_pairs_ak_strategy(snapshot: HandSnapshot) -> Action:
    if not snapshot.hero_to_act:
        return Action(ActionKind.NONE, "waiting")

    if len(snapshot.hero_hole_cards) < 2:
        return Action(ActionKind.NONE, "unknown_hole_cards")

    bucket, key = classify_hand(snapshot.hero_hole_cards)
    if bucket == HandBucket.OUT:
        if snapshot.street != "preflop":
            dp = _decide_board_trips_and_dp_boat(snapshot)
            if dp is not None:
                return dp
            two_pair = _decide_hero_two_pair(snapshot)
            if two_pair is not None:
                return two_pair
            if _hero_bb_limped_spec_line(snapshot):
                return _decide_suited_connector_postflop(snapshot)
        if snapshot.street == "preflop" and _facing_bet(snapshot):
            jam = _preflop_short_jam_call_fold(snapshot, key)
            if jam is not None:
                return jam
            return Action(ActionKind.FOLD, "pairs_ak_fold_out_of_range")
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, "pairs_ak_check_out")
        return Action(ActionKind.FOLD, "pairs_ak_fold_out")

    if snapshot.street == "preflop":
        if bucket == HandBucket.SMALL_PAIR:
            return _decide_small_pair_preflop(snapshot)
        if bucket == HandBucket.SUITED_CONNECTOR:
            return _decide_suited_connector_preflop(snapshot)
        return _decide_premium_ak_preflop(snapshot, bucket)

    if bucket == HandBucket.SUITED_CONNECTOR:
        return _decide_suited_connector_postflop(snapshot)
    if bucket == HandBucket.SMALL_PAIR:
        return _decide_small_pair_postflop(snapshot)
    if bucket == HandBucket.PREMIUM_PAIR:
        return _decide_premium_postflop(snapshot)
    return _decide_ak_postflop(snapshot)