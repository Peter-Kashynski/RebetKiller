from dataclasses import fields, replace

import pytest

from src.decision.pairs_ak_strategy import _implied_win_pool
from src.poker.hand_eval import speculative_clean_draw_outs, speculative_combo_draw_outs
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot

HOLE = ["Jh", "8s"]
BOARD = ["10h", "Qh", "As", "7s"]


def test_flush_suits_removed_from_straight_outs():
    # 8 straight outs (4 K, 4 9); hearts and spades both two-tone -> 4 clean.
    assert speculative_clean_draw_outs(hole_cards=HOLE, board_cards=BOARD) == 4


def test_one_tone_board_keeps_six():
    # 7c instead of 7s -> only hearts are flush cards, so 6 survive.
    assert speculative_clean_draw_outs(
        hole_cards=HOLE, board_cards=["10h", "Qh", "As", "7c"]
    ) == 6


def test_flush_draw_plus_gutshot_does_not_double_count():
    # 9 hearts + Jd + Jc; Js is dead to a spade flush, Jh is already a flush out.
    assert speculative_clean_draw_outs(
        hole_cards=["Kh", "9h"], board_cards=BOARD
    ) == 11


def test_no_dirty_suits_matches_combo_total():
    hole, board = ["9h", "8h"], ["10h", "Jh", "2c"]
    assert speculative_clean_draw_outs(
        hole_cards=hole, board_cards=board
    ) == speculative_combo_draw_outs(hole_cards=hole, board_cards=board)


def _snap(**over):
    base = dict(
        street="turn",
        board_card_count=4,
        pot=30.0,
        hero_to_act=True,
        to_call=15.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=HOLE,
        board_cards=BOARD,
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=100.0, street_bet=15.0),
            "3": SeatSnapshot(anchor="3", occupied=True, stack=100.0),
            "4": SeatSnapshot(anchor="4", occupied=True, stack=100.0),
            "5": SeatSnapshot(anchor="5", occupied=True, stack=60.0, is_hero=True),
        },
    )
    base.update(over)
    return HandSnapshot(**base)


def test_pool_counts_aggressor_full_and_others_half():
    # 30 pot + 15 call + 100 aggressor + 50 + 50 = 245
    assert _implied_win_pool(_snap(), 15.0) == pytest.approx(245.0)


def test_pool_skips_folded_seats():
    snap = _snap()
    snap.seats["4"].folded = True
    assert _implied_win_pool(snap, 15.0) == pytest.approx(195.0)


def test_partner_stack_is_excluded():
    if "partner_anchor" not in {f.name for f in fields(HandSnapshot)}:
        pytest.skip("HandSnapshot has no partner_anchor")
    assert _implied_win_pool(replace(_snap(), partner_anchor="3"), 15.0) == pytest.approx(195.0)