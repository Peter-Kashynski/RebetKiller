from src.decision.action import ActionKind
from src.decision.pairs_ak_strategy import decide_pairs_ak_strategy
from src.poker.hand_eval import (
    hero_one_card_board_trips,
    hero_trips_kicker_tier,
    hero_weak_one_card_board_trips,
)
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def test_one_card_trips_detection_q9_on_99k():
    board = ["9c", "9h", "Kd", "4s", "2c"]
    assert hero_one_card_board_trips(
        hole_cards=["Qh", "9d"], board_cards=board
    ) == (9, 12)
    assert hero_trips_kicker_tier(hole_cards=["Qh", "9d"], board_cards=board) == 3
    assert hero_weak_one_card_board_trips(
        hole_cards=["Qh", "9d"], board_cards=board
    )


def test_k9_on_99k_is_boat_not_one_card_trips():
    """King on board pairs — K9 is 9s full of kings, not weak-trips line."""
    board = ["9c", "9h", "Kd", "4s", "2c"]
    assert hero_one_card_board_trips(
        hole_cards=["Kh", "9d"], board_cards=board
    ) is None


def test_nut_trips_a9_not_weak_line():
    board = ["9c", "9h", "3d", "2s", "5c"]
    assert hero_trips_kicker_tier(hole_cards=["Ah", "9d"], board_cards=board) == 1
    assert not hero_weak_one_card_board_trips(
        hole_cards=["Ah", "9d"], board_cards=board
    )


def test_strong_trips_ac6_turn_raises_vs_75pct_limped():
    """Suited A6 — trips with ace kicker; must not spec_no_draw_fold."""
    board = ["3c", "6s", "2d", "6d"]
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=16.0,
        hero_to_act=True,
        to_call=12.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Ac", "6c"],
        board_cards=board,
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=70.0, street_bet=12.0, is_hero=False
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=70.0, is_hero=True),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 50
    assert act.reason == "strong_trips_raise_vs_bet"


def _bb_limp_snap(**kwargs) -> HandSnapshot:
    base = dict(
        hero_to_act=True,
        hero_bb_limped_pot=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        seats={
            "2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True),
        },
    )
    base.update(kwargs)
    return HandSnapshot(**base)


def test_weak_trips_flop_call_half_pot():
    snap = _bb_limp_snap(
        street="flop",
        board_card_count=3,
        pot=40.0,
        to_call=20.0,
        hero_hole_cards=["Qh", "9d"],
        board_cards=["9c", "9h", "Kd"],
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "weak_trips_flop_call"


def test_weak_trips_flop_fold_overbet():
    snap = _bb_limp_snap(
        street="flop",
        board_card_count=3,
        pot=40.0,
        to_call=45.0,
        hero_hole_cards=["Qh", "9d"],
        board_cards=["9c", "9h", "Kd"],
    )
    assert decide_pairs_ak_strategy(snap).reason == "weak_trips_flop_overbet"


def test_weak_trips_turn_call_75pct():
    snap = _bb_limp_snap(
        street="turn",
        board_card_count=4,
        pot=80.0,
        to_call=50.0,
        hero_hole_cards=["Qh", "9d"],
        board_cards=["9c", "9h", "Kd", "2s"],
    )
    assert decide_pairs_ak_strategy(snap).reason == "weak_trips_call"


def test_weak_trips_turn_fold_over_75pct():
    snap = _bb_limp_snap(
        street="turn",
        board_card_count=4,
        pot=80.0,
        to_call=65.0,
        hero_hole_cards=["Qh", "9d"],
        board_cards=["9c", "9h", "Kd", "2s"],
    )
    assert decide_pairs_ak_strategy(snap).reason == "weak_trips_overbet"


def test_weak_trips_fold_bet_and_raise():
    snap = _bb_limp_snap(
        street="flop",
        board_card_count=3,
        pot=60.0,
        to_call=25.0,
        hero_hole_cards=["Qh", "9d"],
        board_cards=["9c", "9h", "Kd"],
        hero_street_bet=0.0,
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=70.0, street_bet=10.0
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=80.0, is_hero=True, street_bet=0.0
            ),
            "3": SeatSnapshot(
                anchor="3", occupied=True, stack=90.0, street_bet=35.0
            ),
        },
    )
    assert decide_pairs_ak_strategy(snap).reason == "weak_trips_fold_reraise"


def test_weak_trips_fold_after_hero_called_then_raise():
    snap = _bb_limp_snap(
        street="turn",
        board_card_count=4,
        pot=100.0,
        to_call=30.0,
        hero_hole_cards=["Qh", "9d"],
        board_cards=["9c", "9h", "Kd", "2s"],
        hero_street_bet=20.0,
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=70.0, street_bet=20.0
            ),
            "2": SeatSnapshot(
                anchor="2",
                occupied=True,
                stack=80.0,
                is_hero=True,
                street_bet=20.0,
            ),
            "3": SeatSnapshot(
                anchor="3", occupied=True, stack=90.0, street_bet=50.0
            ),
        },
    )
    assert decide_pairs_ak_strategy(snap).reason == "weak_trips_fold_reraise"


def test_weak_trips_check_when_free():
    snap = _bb_limp_snap(
        street="river",
        board_card_count=5,
        pot=90.0,
        to_call=0.0,
        opponent_checked=True,
        action_labels=["CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["Qh", "9d"],
        board_cards=["9c", "9h", "Kd", "2s", "3d"],
    )
    assert decide_pairs_ak_strategy(snap).reason == "weak_trips_check"


def test_weak_trips_flop_checked_through_turn_leads_75():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=20.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=True,
        premium_top_set_flop_line="check_check",
        hero_hole_cards=["Qh", "9d"],
        board_cards=["9c", "9h", "Kd", "2s"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 75
    assert act.reason == "trips_delay_turn_bet_75"


def test_strong_trips_turn_checked_through_keeps_own_line():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=24.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=True,
        turn_street_check_through=True,
        hero_hole_cards=["Ac", "6c"],
        board_cards=["3c", "6s", "2d", "6d", "9h"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 50
    assert act.reason == "strong_trips_lead_half"


def test_weak_trips_after_turn_75_river_bets_50_and_folds_to_raise():
    snap_bet = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=50.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=True,
        premium_top_set_flop_line="check_check",
        hero_turn_wager_line="bet_called",
        hero_hole_cards=["Qh", "9d"],
        board_cards=["9c", "9h", "Kd", "2s", "3d"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(snap_bet)
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 50
    assert act.reason == "trips_delay_river_bet_50"

    snap_fold = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=70.0,
        hero_to_act=True,
        to_call=30.0,
        hero_street_bet=25.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        premium_top_set_flop_line="check_check",
        hero_turn_wager_line="bet_called",
        hero_hole_cards=["Qh", "9d"],
        board_cards=["9c", "9h", "Kd", "2s", "3d"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=40.0,
                street_bet=55.0,
                is_hero=False,
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=40.0, street_bet=25.0, is_hero=True
            ),
        },
    )
    fold = decide_pairs_ak_strategy(snap_fold)
    assert fold.kind == ActionKind.FOLD
    assert fold.reason == "trips_delay_fold_raise"