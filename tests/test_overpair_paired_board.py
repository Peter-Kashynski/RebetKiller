from src.decision.action import ActionKind
from src.decision.pairs_ak_strategy import decide_pairs_ak_strategy
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def _vs_bet(*, street, board, to_call, pot):
    return HandSnapshot(
        street=street,
        board_card_count=len(board),
        pot=pot,
        hero_to_act=True,
        to_call=to_call,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["8h", "8c"],
        board_cards=list(board),
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=60.0, street_bet=to_call, is_hero=False
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=60.0, is_hero=True),
        },
    )


def test_overpair_folds_any_turn_bet_on_paired_board():
    act = decide_pairs_ak_strategy(
        _vs_bet(street="turn", board=["7d", "5s", "2c", "7h"], to_call=2.0, pot=30.0)
    )
    assert act.kind == ActionKind.FOLD
    assert act.reason == "mine_overpair_turn_fold_paired"


def test_overpair_folds_half_pot_river_bet_on_paired_board():
    act = decide_pairs_ak_strategy(
        _vs_bet(
            street="river",
            board=["7d", "5s", "2c", "3h", "7h"],
            to_call=15.0,
            pot=30.0,
        )
    )
    assert act.kind == ActionKind.FOLD
    assert act.reason == "mine_overpair_river_fold_paired"


def test_overpair_still_calls_half_pot_flop_on_paired_board():
    act = decide_pairs_ak_strategy(
        _vs_bet(street="flop", board=["7d", "7s", "2c"], to_call=8.0, pot=24.0)
    )
    assert act.kind == ActionKind.CALL
    assert act.reason == "mine_overpair_flop_call_half"


def test_overpair_still_calls_half_pot_turn_on_unpaired_board():
    act = decide_pairs_ak_strategy(
        _vs_bet(street="turn", board=["7d", "5s", "2c", "3h"], to_call=10.0, pot=30.0)
    )
    assert act.kind == ActionKind.CALL
    assert act.reason == "mine_overpair_turn_call_half"
