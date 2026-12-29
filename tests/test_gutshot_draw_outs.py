from src.decision.pairs_ak_strategy import speculative_spec_draw_call_ok
from src.poker.hand_eval import (
    gutshot_straight_draw_outs,
    one_card_draw_completes_other_two_card_straights,
    one_card_straight_draw_outs,
    speculative_combo_draw_outs,
)
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def test_wheel_gutshot_ad4d_on_3h_10s_5d():
    hole = ["Ad", "4d"]
    board = ["3h", "10s", "5d"]
    assert gutshot_straight_draw_outs(hole_cards=hole, board_cards=board) == 4
    assert speculative_combo_draw_outs(hole_cards=hole, board_cards=board) == 4


def test_ad4d_gutshot_has_implied_odds_vs_pot_bet():
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=2.5,
        hero_to_act=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        to_call=2.5,
        board_cards=["3h", "10s", "5d"],
        hero_hole_cards=["Ad", "4d"],
        seats={
            "v1": SeatSnapshot(
                anchor="v1",
                occupied=True,
                stack=50.0,
                is_hero=False,
            ),
            "hero": SeatSnapshot(
                anchor="hero",
                occupied=True,
                stack=47.0,
                is_hero=True,
            ),
        },
        occupied_seat_count=2,
    )
    assert speculative_spec_draw_call_ok(snap)


def _draw_snap(*, hole, board, pot, to_call, villain_stack):
    return HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=pot,
        hero_to_act=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        to_call=to_call,
        board_cards=board,
        hero_hole_cards=hole,
        seats={
            "v1": SeatSnapshot(
                anchor="v1",
                occupied=True,
                stack=villain_stack,
                street_bet=to_call,
                is_hero=False,
            ),
            "hero": SeatSnapshot(
                anchor="hero",
                occupied=True,
                stack=40.0,
                is_hero=True,
            ),
        },
        occupied_seat_count=2,
    )


def test_96_on_jt8_is_one_card_draw_with_the_nine():
    hole = ["9c", "6d"]
    board = ["10d", "Jh", "8h"]
    assert one_card_straight_draw_outs(hole_cards=hole, board_cards=board) == 8
    assert speculative_combo_draw_outs(hole_cards=hole, board_cards=board) == 8
    assert one_card_draw_completes_other_two_card_straights(
        hole_cards=hole, board_cards=board
    )


def test_92_on_jt8_same_one_card_draw_as_96():
    hole = ["9c", "2d"]
    board = ["10d", "Jh", "8h"]
    assert one_card_straight_draw_outs(hole_cards=hole, board_cards=board) == 8
    assert speculative_combo_draw_outs(hole_cards=hole, board_cards=board) == 8


def test_96_on_jt8_live_pool_still_calls_with_eight_outs():
    """Live pool 65.61 covers the doubled 8-out bar of about 35."""
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=2.5,
        hero_to_act=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        to_call=2.0,
        board_cards=["10d", "Jh", "8h"],
        hero_hole_cards=["9c", "6d"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=24.82, is_hero=False),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=10.1, is_hero=False),
            "5": SeatSnapshot(
                anchor="5", occupied=True, stack=26.19, street_bet=2.0, is_hero=False
            ),
            "8": SeatSnapshot(
                anchor="8", occupied=True, stack=37.69, is_hero=True
            ),
        },
        occupied_seat_count=4,
    )
    assert speculative_spec_draw_call_ok(snap)


def test_96_on_jt8_folds_when_doubled_one_card_odds_are_short():
    snap = _draw_snap(
        hole=["9c", "6d"],
        board=["10d", "Jh", "8h"],
        pot=2.5,
        to_call=2.0,
        villain_stack=20.0,
    )
    assert not speculative_spec_draw_call_ok(snap)


def test_two_card_oesd_does_not_use_one_card_doubled_odds():
    hole = ["7h", "6h"]
    board = ["8d", "5c", "Th"]
    assert not one_card_draw_completes_other_two_card_straights(
        hole_cards=hole, board_cards=board
    )
