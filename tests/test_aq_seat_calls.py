import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

import src.decision.pairs_ak_strategy as pa
from src.decision.action import ActionKind
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot
from src.poker.position_8max import TableLayout8

SB = "1"
BB = "2"
BTN = "8"


@pytest.fixture(autouse=True)
def btn_on_eight(monkeypatch):
    # config button_anchor is null, so pin the layout: 8 is BTN, 1 is SB.
    monkeypatch.setattr(pa, "_load_table_layout", lambda _snap: TableLayout8(button_anchor=8))


def _snap(hero_anchor, hero, *, hero_bet=0.0, hero_stack=80.0, others=(),
          to_call=1.0):
    seats = {
        SB: SeatSnapshot(anchor=SB, occupied=True, stack=80.0, street_bet=0.5),
        BB: SeatSnapshot(anchor=BB, occupied=True, stack=80.0, street_bet=1.0),
    }
    seats[hero_anchor] = SeatSnapshot(
        anchor=hero_anchor, occupied=True, stack=hero_stack, is_hero=True,
        name="bobbymack", street_bet=hero_bet,
    )
    for anchor, bet, stack in others:
        seats[anchor] = SeatSnapshot(
            anchor=anchor, occupied=True, stack=stack, street_bet=bet
        )
    return HandSnapshot(
        street="preflop", board_card_count=0, pot=2.0, hero_to_act=True,
        to_call=to_call, action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call", hero_hole_cards=hero, board_cards=[], seats=seats,
    )


def test_aqo_completes_in_the_sb_when_deep():
    snap = _snap(SB, ["Ad", "Qc"], hero_bet=0.5, hero_stack=200.0,
                 others=[("5", 1.0, 200.0)], to_call=0.5)
    act = pa.decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "aqo_seat_limp_call"


def test_aqs_completes_in_the_sb():
    snap = _snap(SB, ["Ah", "Qh"], hero_bet=0.5, others=[("5", 1.0, 80.0)], to_call=0.5)
    act = pa.decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "aqs_seat_limp_call"


def test_aqo_limps_on_the_button_when_deep():
    snap = _snap(BTN, ["Ad", "Qc"], hero_stack=200.0,
                 others=[("5", 1.0, 200.0)], to_call=1.0)
    act = pa.decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "aqo_seat_limp_call"


def test_aqo_calls_a_min_open_in_the_sb():
    snap = _snap(SB, ["Ad", "Qc"], hero_bet=0.5, hero_stack=200.0,
                 others=[("5", 2.0, 200.0)], to_call=1.5)
    act = pa.decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert "seat_limp_call" in act.reason


def test_aqo_deep_still_folds_to_a_big_open_in_the_sb():
    snap = _snap(SB, ["Ad", "Qc"], hero_bet=0.5, hero_stack=200.0,
                 others=[("5", 3.0, 200.0)], to_call=2.5)
    act = pa.decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "aqo_deep_fold"


def test_aqs_min_open_in_the_button_calls():
    snap = _snap(BTN, ["Ah", "Qh"], others=[("5", 2.0, 80.0)], to_call=2.0)
    act = pa.decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL