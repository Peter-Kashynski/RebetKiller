from src.decision.action import ActionKind
from src.decision.pairs_ak_strategy import decide_pairs_ak_strategy
from src.poker.hand_eval import (
    board_quads_chop_river,
    trips_board_boat_invulnerable,
    trips_board_boat_tier,
)
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def _snap(**kwargs) -> HandSnapshot:
    base = dict(
        hero_to_act=True,
        action_labels=["CHECK", "BET"],
        check_call_mode="check",
        to_call=0.0,
        seats={
            "2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True),
        },
    )
    base.update(kwargs)
    return HandSnapshot(**base)


def test_98s_river_second_boat_on_333a9_is_second_tier():
    hole = ["8c", "9c"]
    board = ["3d", "3h", "3s", "Ah", "9d"]
    assert trips_board_boat_tier(hole_cards=hole, board_cards=board) == "second"


def test_turn_3339_with_9_bets_half_when_checked_to():
    act = decide_pairs_ak_strategy(
        _snap(
            street="turn",
            board_card_count=4,
            pot=10.0,
            opponent_checked=True,
            hero_hole_cards=["9c", "8c"],
            board_cards=["3d", "3h", "3s", "9d"],
        )
    )
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 50
    assert act.reason == "trips_boat_turn_bet_half"


def test_turn_3339_with_9_calls_pot_and_folds_overbet():
    call = decide_pairs_ak_strategy(
        _snap(
            street="turn",
            board_card_count=4,
            pot=20.0,
            to_call=20.0,
            action_labels=["FOLD", "CALL", "RAISE"],
            check_call_mode="call",
            hero_hole_cards=["9c", "8c"],
            board_cards=["3d", "3h", "3s", "9d"],
        )
    )
    assert call.kind == ActionKind.CALL
    fold = decide_pairs_ak_strategy(
        _snap(
            street="turn",
            board_card_count=4,
            pot=20.0,
            to_call=25.0,
            action_labels=["FOLD", "CALL", "RAISE"],
            check_call_mode="call",
            hero_hole_cards=["9c", "8c"],
            board_cards=["3d", "3h", "3s", "9d"],
        )
    )
    assert fold.kind == ActionKind.FOLD


def test_turn_3339_with_9_folds_to_raise():
    act = decide_pairs_ak_strategy(
        _snap(
            street="turn",
            board_card_count=4,
            pot=30.0,
            to_call=15.0,
            hero_street_bet=5.0,
            action_labels=["FOLD", "CALL", "RAISE"],
            check_call_mode="call",
            hero_hole_cards=["9c", "8c"],
            board_cards=["3d", "3h", "3s", "9d"],
            seats={
                "1": SeatSnapshot(
                    anchor="1", occupied=True, stack=60.0, street_bet=20.0
                ),
                "2": SeatSnapshot(
                    anchor="2", occupied=True, stack=80.0, street_bet=5.0, is_hero=True
                ),
            },
        )
    )
    assert act.kind == ActionKind.FOLD
    assert act.reason == "trips_boat_turn_fold_raise"


def test_turn_333a_with_9_checks():
    act = decide_pairs_ak_strategy(
        _snap(
            street="turn",
            board_card_count=4,
            pot=10.0,
            hero_hole_cards=["8c", "9c"],
            board_cards=["3d", "3h", "3s", "Ah"],
        )
    )
    assert act.kind == ActionKind.CHECK
    assert act.reason == "trips_board_air_check"


def test_river_second_boat_after_turn_boat_checks_unless_last():
    checked = decide_pairs_ak_strategy(
        _snap(
            street="river",
            board_card_count=5,
            pot=12.0,
            hero_hole_cards=["9c", "8c"],
            board_cards=["3d", "3h", "3s", "9d", "Ah"],
        )
    )
    assert checked.kind == ActionKind.CHECK
    last = decide_pairs_ak_strategy(
        _snap(
            street="river",
            board_card_count=5,
            pot=12.0,
            opponent_checked=True,
            hero_hole_cards=["9c", "8c"],
            board_cards=["3d", "3h", "3s", "9d", "Ah"],
        )
    )
    assert last.kind == ActionKind.BET_POT_PERCENT
    assert last.raise_pot_percent == 33


def test_river_second_boat_calls_33_pot_only():
    call = decide_pairs_ak_strategy(
        _snap(
            street="river",
            board_card_count=5,
            pot=30.0,
            to_call=9.0,
            action_labels=["FOLD", "CALL", "RAISE"],
            check_call_mode="call",
            hero_hole_cards=["9c", "8c"],
            board_cards=["3d", "3h", "3s", "9d", "Ah"],
        )
    )
    assert call.kind == ActionKind.CALL
    fold = decide_pairs_ak_strategy(
        _snap(
            street="river",
            board_card_count=5,
            pot=30.0,
            to_call=12.0,
            action_labels=["FOLD", "CALL", "RAISE"],
            check_call_mode="call",
            hero_hole_cards=["9c", "8c"],
            board_cards=["3d", "3h", "3s", "9d", "Ah"],
        )
    )
    assert fold.kind == ActionKind.FOLD


def test_rivered_second_boat_98s_on_333a9_bets_half():
    act = decide_pairs_ak_strategy(
        _snap(
            street="river",
            board_card_count=5,
            pot=8.0,
            opponent_checked=True,
            turn_street_check_through=True,
            hero_hole_cards=["8c", "9c"],
            board_cards=["3d", "3h", "3s", "Ah", "9d"],
        )
    )
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 50
    assert act.reason == "trips_second_boat_rivered_bet_half"


def test_rivered_second_boat_calls_half_pot():
    call = decide_pairs_ak_strategy(
        _snap(
            street="river",
            board_card_count=5,
            pot=20.0,
            to_call=10.0,
            action_labels=["FOLD", "CALL", "RAISE"],
            check_call_mode="call",
            turn_street_check_through=True,
            hero_hole_cards=["8c", "9c"],
            board_cards=["3d", "3h", "3s", "Ah", "9d"],
        )
    )
    assert call.kind == ActionKind.CALL
    fold = decide_pairs_ak_strategy(
        _snap(
            street="river",
            board_card_count=5,
            pot=20.0,
            to_call=12.0,
            action_labels=["FOLD", "CALL", "RAISE"],
            check_call_mode="call",
            turn_street_check_through=True,
            hero_hole_cards=["8c", "9c"],
            board_cards=["3d", "3h", "3s", "Ah", "9d"],
        )
    )
    assert fold.kind == ActionKind.FOLD


def test_turn_top_boat_ace_calls_3x_raise():
    assert trips_board_boat_invulnerable(
        hole_cards=["Ah", "Kd"], board_cards=["3d", "3h", "3s", "Ac"]
    )
    act = decide_pairs_ak_strategy(
        _snap(
            street="turn",
            board_card_count=4,
            pot=30.0,
            to_call=20.0,
            hero_street_bet=10.0,
            action_labels=["FOLD", "CALL", "RAISE"],
            check_call_mode="call",
            hero_hole_cards=["Ah", "Kd"],
            board_cards=["3d", "3h", "3s", "Ac"],
            seats={
                "1": SeatSnapshot(
                    anchor="1", occupied=True, stack=50.0, street_bet=30.0
                ),
                "2": SeatSnapshot(
                    anchor="2", occupied=True, stack=70.0, street_bet=10.0, is_hero=True
                ),
            },
        )
    )
    assert act.kind == ActionKind.CALL
    assert act.reason == "trips_top_boat_turn_call_raise_3x"


def test_river_top_boat_after_turn_bet_called_bets_half_and_calls_35x():
    bet = decide_pairs_ak_strategy(
        _snap(
            street="river",
            board_card_count=5,
            pot=20.0,
            opponent_checked=True,
            hero_turn_wager_line="bet_called",
            hero_hole_cards=["Ah", "Kd"],
            board_cards=["3d", "3h", "3s", "Ac", "9d"],
        )
    )
    assert bet.kind == ActionKind.BET_POT_PERCENT
    assert bet.raise_pot_percent == 50
    call = decide_pairs_ak_strategy(
        _snap(
            street="river",
            board_card_count=5,
            pot=40.0,
            to_call=25.0,
            hero_street_bet=10.0,
            hero_turn_wager_line="bet_called",
            action_labels=["FOLD", "CALL", "RAISE"],
            check_call_mode="call",
            hero_hole_cards=["Ah", "Kd"],
            board_cards=["3d", "3h", "3s", "Ac", "9d"],
            seats={
                "1": SeatSnapshot(
                    anchor="1", occupied=True, stack=40.0, street_bet=35.0
                ),
                "2": SeatSnapshot(
                    anchor="2", occupied=True, stack=70.0, street_bet=10.0, is_hero=True
                ),
            },
        )
    )
    assert call.kind == ActionKind.CALL
    assert call.reason == "trips_top_boat_river_call_raise_35x"


def test_river_top_boat_after_turn_raise_calls_pot():
    act = decide_pairs_ak_strategy(
        _snap(
            street="river",
            board_card_count=5,
            pot=40.0,
            to_call=40.0,
            hero_turn_wager_line="bet_raised_called",
            action_labels=["FOLD", "CALL", "RAISE"],
            check_call_mode="call",
            hero_hole_cards=["Ah", "Kd"],
            board_cards=["3d", "3h", "3s", "Ac", "9d"],
        )
    )
    assert act.kind == ActionKind.CALL


def test_board_quads_chop_never_folds_and_bets_pot():
    assert board_quads_chop_river(["3d", "3h", "3s", "3c", "Ah"])
    bet = decide_pairs_ak_strategy(
        _snap(
            street="river",
            board_card_count=5,
            pot=16.0,
            opponent_checked=True,
            hero_hole_cards=["8c", "9c"],
            board_cards=["3d", "3h", "3s", "3c", "Ah"],
        )
    )
    assert bet.kind == ActionKind.BET_POT_PERCENT
    assert bet.raise_pot_percent == 100
    facing = decide_pairs_ak_strategy(
        _snap(
            street="river",
            board_card_count=5,
            pot=40.0,
            to_call=50.0,
            action_labels=["FOLD", "CALL", "RAISE"],
            check_call_mode="call",
            hero_hole_cards=["2c", "7d"],
            board_cards=["3d", "3h", "3s", "3c", "Ah"],
        )
    )
    assert facing.kind == ActionKind.RAISE
    assert facing.raise_pot_percent == 100
