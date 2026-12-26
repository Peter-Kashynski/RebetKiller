from src.decision.action import ActionKind
from src.decision.pairs_ak_strategy import decide_pairs_ak_strategy, scary_turn_boat_call_ok
from src.poker.hand_eval import river_boat_outs
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def test_river_boat_outs_two_pair_on_turn():
    outs = river_boat_outs(
        hole_cards=["9h", "8h"],
        board_cards=["9d", "8c", "7s", "6s"],
    )
    assert outs >= 4


def test_scary_turn_boat_uses_equilibrium_times_1_5():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=20.0,
        hero_to_act=True,
        to_call=8.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["9h", "8h"],
        board_cards=["9d", "8c", "7s", "6s"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=200.0, is_hero=False),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=200.0, is_hero=True),
        },
    )
    assert scary_turn_boat_call_ok(snap)
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "two_pair_scary_call_boat_odds"