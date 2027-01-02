import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.decision.action import ActionKind
from src.decision.pairs_ak_strategy import _decide_hero_nuts
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def _snap(hole, board, *, to_call=17.72, pot=35.72):
    seats = {
        "2": SeatSnapshot(anchor="2", occupied=True, stack=100.0, street_bet=0.0, is_hero=True),
        "5": SeatSnapshot(anchor="5", occupied=True, stack=100.0, street_bet=22.22, is_hero=False),
    }
    return HandSnapshot(
        street="river",
        board_card_count=len(board),
        pot=pot,
        to_call=to_call,
        opponent_bet=22.22,
        hero_to_act=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=list(hole),
        board_cards=list(board),
        seats=seats,
        occupied_seat_count=2,
    )


def test_nut_straight_is_never_folded():
    action = _decide_hero_nuts(_snap(["Qd", "Kd"], ["8s", "Qc", "Jh", "10c", "Ad"]))
    assert action is not None
    assert action.kind == ActionKind.CALL
    assert action.reason == "hero_nuts_call"


def test_nut_flush_is_never_folded():
    action = _decide_hero_nuts(_snap(["Ad", "Kd"], ["2d", "7d", "9d", "Qc", "3s"]))
    assert action is not None
    assert action.kind == ActionKind.CALL


def test_paired_board_is_left_to_the_normal_rules():
    assert _decide_hero_nuts(_snap(["Qd", "Kd"], ["8s", "Qc", "Jh", "10c", "Qh"])) is None


def test_flush_board_blocks_the_straight_nuts():
    assert _decide_hero_nuts(_snap(["Qd", "Kd"], ["8c", "Qc", "Jh", "10c", "Ad"])) is None
