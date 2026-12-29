from src.decision.action import ActionKind
from src.decision.pairs_ak_strategy import decide_pairs_ak_strategy
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def _raise_over_bet(
    *,
    hole,
    board,
    hero_bet=6.0,
    villain_bet=12.60,
    pot=26.60,
    street="river",
):
    to_call = villain_bet - hero_bet
    return HandSnapshot(
        street=street,
        board_card_count=len(board),
        pot=pot,
        hero_to_act=True,
        to_call=to_call,
        hero_street_bet=hero_bet,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=list(hole),
        board_cards=list(board),
        seats={
            "2": SeatSnapshot(
                anchor="2",
                occupied=True,
                stack=80.0,
                street_bet=hero_bet,
                is_hero=True,
            ),
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=60.0,
                street_bet=villain_bet,
                is_hero=False,
            ),
        },
    )


def test_nut_flush_reraises_75_when_ace_on_board():
    act = decide_pairs_ak_strategy(
        _raise_over_bet(
            hole=["Kh", "Qh"],
            board=["Ah", "6h", "7h", "2c", "3d"],
        )
    )
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 75
    assert act.reason == "spec_flush_xr_75"


def test_second_nut_flush_reraises_75_when_ace_on_board():
    act = decide_pairs_ak_strategy(
        _raise_over_bet(
            hole=["Qh", "Jh"],
            board=["Ah", "6h", "7h", "2c", "3d"],
        )
    )
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 75
    assert act.reason == "spec_flush_xr_75"


def test_third_nut_flush_calls_raise_under_3x():
    act = decide_pairs_ak_strategy(
        _raise_over_bet(
            hole=["Jh", "Th"],
            board=["Ah", "6h", "7h", "2c", "3d"],
        )
    )
    assert act.kind == ActionKind.CALL
    assert act.reason == "spec_flush_call_raise"


def test_third_nut_flush_folds_raise_over_3x():
    act = decide_pairs_ak_strategy(
        _raise_over_bet(
            hole=["Jh", "Th"],
            board=["Ah", "6h", "7h", "2c", "3d"],
            hero_bet=25.0,
            villain_bet=76.0,
            pot=40.0,
        )
    )
    assert act.kind == ActionKind.FOLD
    assert act.reason == "spec_flush_fold_raise_over_3x"


def test_third_nut_flush_calls_raise_at_3x():
    act = decide_pairs_ak_strategy(
        _raise_over_bet(
            hole=["Jh", "Th"],
            board=["Ah", "6h", "7h", "2c", "3d"],
            hero_bet=25.0,
            villain_bet=75.0,
            pot=40.0,
        )
    )
    assert act.kind == ActionKind.CALL
    assert act.reason == "spec_flush_call_raise"
