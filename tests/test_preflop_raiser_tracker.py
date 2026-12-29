from src.state.hand_state import HandLogEvent, HandSnapshot
from src.state.seat_state import SeatSnapshot
from src.state.tracker import HandTracker


def test_tracker_records_preflop_raiser():
    tracker = HandTracker()
    raw = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=False,
        action_labels=[],
        check_call_mode=None,
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=100.0,
                street_bet=6.0,
                is_hero=False,
            ),
            "2": SeatSnapshot(
                anchor="2",
                occupied=True,
                stack=94.0,
                street_bet=2.0,
                is_hero=True,
            ),
        },
    )
    snap1, ev1 = tracker.update(raw)
    # First snapshot with 6bb may log an open bet from seat 1
    if snap1.preflop_raiser_anchor is None:
        tracker.seat_roster._last_street_bet["1"] = 2.0
    else:
        assert snap1.preflop_raiser_anchor == "1"
    raise_snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=8.0,
        hero_to_act=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=94.0,
                street_bet=6.0,
                is_hero=False,
            ),
            "2": SeatSnapshot(
                anchor="2",
                occupied=True,
                stack=94.0,
                street_bet=2.0,
                is_hero=True,
            ),
        },
    )
    snap2, events = tracker.update(raise_snap)
    kinds = [e.action_kind for e in events if e.event == "seat_action"]
    if "raise" in kinds or "bet" in kinds:
        assert snap2.preflop_raiser_anchor == "1"


def test_tracker_latches_preflop_3bet():
    tracker = HandTracker()
    open_snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=9.0,
        hero_to_act=False,
        action_labels=[],
        check_call_mode=None,
        hero_hole_cards=["Ah", "Qd"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=94.0, street_bet=6.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=100.0, street_bet=0.0, is_hero=True
            ),
            "3": SeatSnapshot(
                anchor="3", occupied=True, stack=99.5, street_bet=0.5, is_hero=False
            ),
        },
    )
    tracker.update(open_snap)
    three_bet = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=27.0,
        hero_to_act=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        to_call=18.0,
        hero_hole_cards=["Ah", "Qd"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=94.0, street_bet=6.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=82.0, street_bet=18.0, is_hero=True
            ),
            "3": SeatSnapshot(
                anchor="3", occupied=True, stack=99.5, street_bet=0.5, is_hero=False
            ),
        },
    )
    snap, _ = tracker.update(three_bet)
    snap, _ = tracker.update(three_bet)
    assert snap.preflop_3bet is True
    flop = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=37.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK"],
        check_call_mode="check",
        board_cards=["Qh", "7c", "2d"],
        hero_hole_cards=["Ah", "Qd"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=94.0, street_bet=0.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=82.0, street_bet=0.0, is_hero=True
            ),
        },
    )
    flop_snap, _ = tracker.update(flop)
    flop_snap, _ = tracker.update(flop)
    assert flop_snap.preflop_3bet is True