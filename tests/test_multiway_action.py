from src.state.seat_state import SeatSnapshot
from src.state.seat_tracker import (
    SeatRosterTracker,
    classify_street_bet_action,
    facing_street_bet_max,
    infer_preflop_bb,
)


def test_classify_open_bet():
    assert (
        classify_street_bet_action(
            new_bet=4.0, prev_bet=None, facing_max=0, street="flop"
        )
        == "bet"
    )


def test_classify_raise_over_bet():
    assert (
        classify_street_bet_action(
            new_bet=12.0, prev_bet=4.0, facing_max=4.0, street="flop"
        )
        == "raise"
    )


def test_infer_preflop_bb_not_current_raise_level():
    seats = {
        "1": SeatSnapshot("1", True, street_bet=2.0),
        "2": SeatSnapshot("2", True, street_bet=1.0),
        "3": SeatSnapshot("3", True, street_bet=6.0),
    }
    assert infer_preflop_bb(seats) == 2.0


def test_infer_preflop_bb_folded_blinds_still_posted():
    seats = {
        "1": SeatSnapshot("1", True, street_bet=2.4, is_hero=True),
        "3": SeatSnapshot("3", True, street_bet=20.0),
        "4": SeatSnapshot("4", True, street_bet=0.3, folded=True),
        "5": SeatSnapshot("5", True, street_bet=0.6, folded=True),
        "6": SeatSnapshot("6", True, street_bet=0.6, folded=True),
    }
    assert infer_preflop_bb(seats) == 0.6


def test_preflop_raise_to_6_over_bb_is_raise():
    assert (
        classify_street_bet_action(
            new_bet=6.0,
            prev_bet=1.0,
            facing_max=2.0,
            street="preflop",
            bb=2.0,
        )
        == "raise"
    )


def test_preflop_bb_post_labeled_not_call():
    assert (
        classify_street_bet_action(
            new_bet=2.0, prev_bet=None, facing_max=1.0, street="preflop", bb=2.0
        )
        == "post_bb"
    )
    assert (
        classify_street_bet_action(
            new_bet=1.0, prev_bet=None, facing_max=0.0, street="preflop", bb=2.0
        )
        == "post_sb"
    )
    assert (
        classify_street_bet_action(
            new_bet=2.0, prev_bet=None, facing_max=2.0, street="preflop", bb=2.0
        )
        == "call"
    )


def test_classify_call():
    assert (
        classify_street_bet_action(
            new_bet=4.0, prev_bet=None, facing_max=4.0, street="flop"
        )
        == "call"
    )


def test_facing_max_excludes_actor():
    seats = {
        "1": SeatSnapshot("1", True, street_bet=6.0),
        "2": SeatSnapshot("2", True, street_bet=4.0),
    }
    assert facing_street_bet_max(seats, exclude_anchor="1") == 4.0


def test_multiway_seat_actions_per_player():
    roster = SeatRosterTracker()
    base = dict(
        street="flop",
        board_count=3,
        pot=10.0,
        hero_to_act=False,
        action_labels=[],
    )
    s1 = SeatSnapshot("1", occupied=True, stack=100.0, name="A")
    s2 = SeatSnapshot("2", occupied=True, stack=100.0, is_hero=True, name="hero")
    s3 = SeatSnapshot("3", occupied=True, stack=100.0, name="C")
    roster.update({"1": s1, "2": s2, "3": s3}, **base)
    s1b = SeatSnapshot(
        "1", occupied=True, stack=100.0, street_bet=4.0, name="A"
    )
    ev = roster.update({"1": s1b, "2": s2, "3": s3}, **base)
    kinds = [e.action_kind for e in ev if e.event == "seat_action"]
    assert "bet" in kinds
    s3f = SeatSnapshot(
        "3", occupied=True, stack=100.0, folded=True, name="C"
    )
    ev2 = roster.update({"1": s1b, "2": s2, "3": s3f}, **base)
    assert any(
        e.event == "seat_action" and e.action_kind == "fold" and e.seat_anchor == "3"
        for e in ev2
    )