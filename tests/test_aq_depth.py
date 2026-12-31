import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.decision.action import ActionKind
from src.decision.pairs_ak_strategy import decide_pairs_ak_strategy
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot

HERO = "5"


def _snap(hero, *, hero_stack, opp_stack=80.0, facing=True, stacks=None,
          folded=()):
    stacks = stacks or {}
    seats = {}
    for anchor, post in (("1", 0.5), ("3", 1.0), ("4", 0.0)):
        seats[anchor] = SeatSnapshot(
            anchor=anchor, occupied=True, stack=stacks.get(anchor, opp_stack),
            street_bet=post, folded=anchor in folded,
        )
    seats[HERO] = SeatSnapshot(
        anchor=HERO, occupied=True, stack=hero_stack, is_hero=True, name="bobbymack",
    )
    return HandSnapshot(
        street="preflop", board_card_count=0, pot=1.5, hero_to_act=True,
        to_call=1.0 if facing else 0.0,
        action_labels=["FOLD", "CALL", "RAISE"] if facing else ["CHECK", "RAISE"],
        check_call_mode="call" if facing else "check",
        hero_hole_cards=hero, board_cards=[], seats=seats,
    )


def test_aqo_folds_when_hero_is_deep():
    act = decide_pairs_ak_strategy(_snap(["Ad", "Qc"], hero_stack=200.0))
    assert act.kind == ActionKind.FOLD
    assert act.reason == "aqo_deep_fold"


def test_aqo_folds_when_an_opponent_is_deep():
    act = decide_pairs_ak_strategy(_snap(["Ad", "Qc"], hero_stack=80.0, opp_stack=200.0))
    assert act.kind == ActionKind.FOLD


def test_aqo_plays_at_a_shallow_table():
    act = decide_pairs_ak_strategy(_snap(["Ad", "Qc"], hero_stack=80.0))
    assert "deep" not in act.reason


def test_aqo_plays_when_the_only_deep_stack_has_folded():
    # Only seat 4 is deep, and it is folded.
    act = decide_pairs_ak_strategy(
        _snap(["Ad", "Qc"], hero_stack=80.0, stacks={"4": 200.0}, folded=("4",))
    )
    assert "deep" not in act.reason


def test_aqo_checks_rather_than_folds_when_nothing_to_call():
    act = decide_pairs_ak_strategy(
        _snap(["Ad", "Qc"], hero_stack=200.0, opp_stack=200.0, facing=False)
    )
    assert act.kind == ActionKind.CHECK


def test_aqs_calls_and_never_raises():
    act = decide_pairs_ak_strategy(_snap(["Ah", "Qh"], hero_stack=80.0))
    assert act.kind == ActionKind.CALL
    assert "aqs_connector" in act.reason


def test_aqs_still_calls_when_deep():
    act = decide_pairs_ak_strategy(
        _snap(["Ah", "Qh"], hero_stack=200.0, opp_stack=200.0)
    )
    assert act.kind == ActionKind.CALL
    assert "deep" not in act.reason