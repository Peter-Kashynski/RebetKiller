from src.dom.snapshot_from_dom import snapshot_from_dom
from src.state.seat_state import SeatSnapshot
from src.state.seat_tracker import SeatRosterTracker
from src.state.tracker import HandTracker


def test_parse_dom_seats_away_treated_as_vacant():
    snap = snapshot_from_dom(
        {
            "ok": True,
            "board_card_count": 0,
            "hero_to_act": False,
            "action_labels": [],
            "seats": {
                "1": {
                    "anchor": "1",
                    "occupied": False,
                    "away": True,
                    "stack": None,
                    "name": "ghost",
                },
                "2": {
                    "anchor": "2",
                    "occupied": True,
                    "away": False,
                    "stack": 100.0,
                    "is_hero": True,
                },
            },
            "occupied_seat_count": 1,
        }
    )
    assert snap.occupied_seat_count == 1
    assert snap.seats["1"].away
    assert not snap.seats["1"].occupied
    assert snap.seats["1"].stack is None


def test_parse_dom_seats_occupied_by_stack():
    snap = snapshot_from_dom(
        {
            "ok": True,
            "board_card_count": 0,
            "hero_to_act": False,
            "action_labels": [],
            "seats": {
                "1": {
                    "anchor": "1",
                    "occupied": True,
                    "stack": 60.0,
                    "street_bet": 2.0,
                    "folded": False,
                    "checked": False,
                    "hole_cards": [],
                    "acting": True,
                    "is_hero": False,
                    "name": "villain",
                },
                "3": {
                    "anchor": "3",
                    "occupied": False,
                    "stack": None,
                },
            },
            "occupied_seat_count": 1,
            "acting_seat_anchor": "1",
        }
    )
    assert snap.occupied_seat_count == 1
    assert snap.seats["1"].occupied and snap.seats["1"].stack == 60.0
    assert snap.seats["1"].street_bet == 2.0
    assert snap.acting_seat_anchor == "1"
    assert "3" not in snap.seats or not snap.seats.get("3", SeatSnapshot("3")).occupied


def test_seat_roster_emits_fold_and_bet():
    roster = SeatRosterTracker()
    base = dict(
        street="flop",
        board_count=3,
        pot=20.0,
        hero_to_act=False,
        action_labels=[],
    )

    s1 = SeatSnapshot(
        anchor="1",
        occupied=True,
        stack=100.0,
        street_bet=None,
        folded=False,
        checked=False,
    )
    events = roster.update({"1": s1}, **base)
    assert any(e.event == "seat_occupied" for e in events)

    s1b = SeatSnapshot(
        anchor="1",
        occupied=True,
        stack=100.0,
        street_bet=4.0,
        folded=False,
        checked=False,
    )
    events = roster.update({"1": s1b}, **base)
    assert any(e.event == "seat_street_bet_changed" for e in events)

    s1c = SeatSnapshot(
        anchor="1",
        occupied=True,
        stack=100.0,
        street_bet=4.0,
        folded=True,
        checked=False,
    )
    events = roster.update({"1": s1c}, **base)
    assert any(e.event == "seat_folded" for e in events)


def test_folded_seat_ignores_stale_street_chips():
    """Folded seats may still show prior-street chips; do not log bet/call."""
    roster = SeatRosterTracker()
    flop = dict(
        street="flop",
        board_count=3,
        pot=61.0,
        hero_to_act=False,
        action_labels=[],
    )
    hero = SeatSnapshot(
        anchor="2",
        occupied=True,
        stack=78.0,
        street_bet=7.0,
        folded=False,
        checked=False,
        is_hero=True,
        name="You",
    )
    roster.update({"2": hero}, **flop)
    folded = SeatSnapshot(
        anchor="2",
        occupied=True,
        stack=78.0,
        street_bet=7.0,
        folded=True,
        checked=False,
        is_hero=True,
        name="You",
    )
    fold_events = roster.update({"2": folded}, **flop)
    assert any(e.event == "seat_folded" for e in fold_events)
    assert not any(e.event == "seat_action" and e.action_kind != "fold" for e in fold_events)

    turn = dict(
        street="turn",
        board_count=4,
        pot=61.0,
        hero_to_act=False,
        action_labels=[],
    )
    turn_events = roster.update({"2": folded}, **turn)
    assert not any(e.event == "seat_action" for e in turn_events)
    assert not any(e.event == "seat_street_bet_changed" for e in turn_events)


def test_hand_tracker_includes_seat_events():
    tracker = HandTracker()
    raw = snapshot_from_dom(
        {
            "ok": True,
            "board_card_count": 0,
            "hero_to_act": False,
            "action_labels": [],
            "seats": {
                "2": {
                    "anchor": "2",
                    "occupied": True,
                    "stack": 50.0,
                    "is_hero": True,
                },
            },
            "occupied_seat_count": 1,
        }
    )
    _, events = tracker.update(raw)
    _, events2 = tracker.update(raw)
    joined = events + events2
    assert any(e.event == "seat_occupied" for e in joined)