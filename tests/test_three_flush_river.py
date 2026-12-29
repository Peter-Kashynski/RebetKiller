from src.decision.action import ActionKind
from src.decision.pairs_ak_strategy import _decide_set_or_straight_three_flush
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def _snap(to_call: float, pot: float) -> HandSnapshot:
    seats = {
        "1": SeatSnapshot(anchor="1", occupied=True, stack=50.0, is_hero=True, name="bobbymack"),
        "2": SeatSnapshot(anchor="2", occupied=True, stack=50.0, street_bet=to_call, name="villain"),
    }
    return HandSnapshot(
        street="river",
        board_card_count=5,
        board_cards=["Jd", "Tc", "4d", "7d", "5c"],
        hero_hole_cards=["8h", "9s"],
        pot=pot,
        to_call=to_call,
        hero_to_act=True,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        seats=seats,
        occupied_seat_count=2,
    )


def test_straight_on_three_flush_calls_sixty_percent():
    act = _decide_set_or_straight_three_flush(_snap(to_call=60.0, pot=100.0))
    assert act is not None
    assert act.kind == ActionKind.CALL
    assert act.reason == "set_straight_3flush_call_half_to_75pot"


def test_straight_on_three_flush_folds_over_75_percent():
    act = _decide_set_or_straight_three_flush(_snap(to_call=80.0, pot=100.0))
    assert act is not None
    assert act.kind == ActionKind.FOLD
    assert act.reason == "set_straight_3flush_fold_over_75pot"
