import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

import src.decision.pairs_ak_strategy as pa
from src.decision.action import ActionKind
from src.poker.position_8max import TableLayout8
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


@pytest.fixture(autouse=True)
def btn_on_eight(monkeypatch):
    monkeypatch.setattr(pa, "_load_table_layout", lambda _s: TableLayout8(button_anchor=8))


def _snap(hero, *, hero_bet=0.25, to_call=0.25, stack=80.0):
    seats = {
        "1": SeatSnapshot(anchor="1", occupied=True, stack=stack, street_bet=hero_bet,
                          is_hero=True, name="bobbymack"),
        "2": SeatSnapshot(anchor="2", occupied=True, stack=stack, street_bet=0.5),
        "5": SeatSnapshot(anchor="5", occupied=True, stack=stack, street_bet=0.5),
    }
    return HandSnapshot(
        street="preflop", board_card_count=0, pot=1.25, hero_to_act=True,
        to_call=to_call, action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call", hero_hole_cards=hero, board_cards=[], seats=seats,
    )


def test_ako_raises_instead_of_completing():
    act = pa.decide_pairs_ak_strategy(_snap(["Kh", "Ac"]))
    assert "sb_limp_complete" not in act.reason
    assert act.kind == ActionKind.RAISE


def test_qq_raises_instead_of_completing():
    act = pa.decide_pairs_ak_strategy(_snap(["Qh", "Qc"], stack=50.0))
    assert "sb_limp_complete" not in act.reason
    assert act.kind == ActionKind.RAISE


def test_speculative_still_completes():
    # 76s is PLAYABLE, so it takes the connector line rather than the complete
    # line; either way it limps in for the cheap price instead of raising.
    act = pa.decide_pairs_ak_strategy(_snap(["7h", "6h"]))
    assert act.kind == ActionKind.CALL
    assert "limp_call" in act.reason
    assert act.raise_to_bb is None


def test_qq_set_mines_once_past_100bb():
    act = pa.decide_pairs_ak_strategy(_snap(["Qh", "Qc"], stack=80.0))
    assert act.kind == ActionKind.CALL
    assert "small_pair" in act.reason
