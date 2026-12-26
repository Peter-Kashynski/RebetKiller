from src.decision.action import ActionKind
from src.decision.pairs_ak_strategy import decide_pairs_ak_strategy
from src.poker.hand_eval import (
    double_paired_nut_boat_bet_pct,
    hero_full_house_trips_pair,
    nut_full_house_on_double_paired_board,
)
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def test_nut_boat_a9_aatt2_board_pair_33_pct():
    board = ["As", "Ah", "Td", "Tc", "2s"]
    assert nut_full_house_on_double_paired_board(board) == (14, 10)
    assert hero_full_house_trips_pair(
        hole_cards=["Ad", "9c"], board_cards=board
    ) == (14, 10)
    assert (
        double_paired_nut_boat_bet_pct(
            hole_cards=["Ad", "9c"], board_cards=board
        )
        == 33
    )


def test_nut_boat_a9_aa933_singleton_pair_75_pct():
    board = ["As", "Ah", "9d", "3c", "3h"]
    assert nut_full_house_on_double_paired_board(board) == (14, 9)
    assert hero_full_house_trips_pair(
        hole_cards=["Ad", "9c"], board_cards=board
    ) == (14, 9)
    assert (
        double_paired_nut_boat_bet_pct(
            hole_cards=["Ad", "9c"], board_cards=board
        )
        == 75
    )


def test_subnut_full_house_not_special_line():
    board = ["As", "Ah", "9d", "3c", "3h"]
    assert (
        double_paired_nut_boat_bet_pct(
            hole_cards=["Ad", "5c"], board_cards=board
        )
        is None
    )


def test_dp_nut_boat_bets_33_when_checked_to():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=100.0,
        hero_to_act=True,
        to_call=0.0,
        opponent_checked=True,
        hero_bb_limped_pot=True,
        action_labels=["CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["Ah", "9h"],
        board_cards=["As", "Ah", "Td", "Tc", "2s"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 33
    assert act.reason == "dp_nut_boat_bet"


def test_dp_nut_boat_raises_75_vs_bet():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=80.0,
        hero_to_act=True,
        to_call=20.0,
        hero_bb_limped_pot=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Ah", "9h"],
        board_cards=["As", "Ah", "9d", "3c", "3h"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 75
    assert "dp_nut_boat_vs_bet" in act.reason