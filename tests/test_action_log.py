from src.dom.snapshot_from_dom import snapshot_from_dom
from src.state.action_log import StreetActionLog, format_action_line
from src.state.hand_state import HandLogEvent
from src.state.tracker import HandTracker


def test_format_lines():
    assert format_action_line(
        seat_anchor="3", seat_name="Ava", is_hero=False, kind="bet", amount=4
    ) == "Ava — bet to 4"
    assert format_action_line(
        seat_anchor="2", seat_name="cornwall", is_hero=True, kind="check", amount=None
    ) == "You — check"


def test_street_log_closes_on_board_change():
    log = StreetActionLog()
    pre = snapshot_from_dom(
        {
            "ok": True,
            "board_card_count": 0,
            "street": "preflop",
            "pot": 12.0,
            "hero_to_act": False,
            "action_labels": [],
            "seats": {
                "1": {"anchor": "1", "occupied": True, "stack": 50, "name": "A"},
            },
        }
    )
    ev1 = HandLogEvent(
        event="seat_action",
        street="preflop",
        board_card_count=0,
        pot=12.0,
        hero_to_act=False,
        action_labels=[],
        seat_anchor="1",
        seat_name="A",
        seat_street_bet=6.0,
        action_kind="raise",
    )
    out = log.ingest(pre, [ev1])
    assert any(e.event == "action_log_line" for e in out)
    assert not any(e.event == "street_pot" for e in out)

    flop = snapshot_from_dom(
        {
            "ok": True,
            "board_card_count": 3,
            "board_cards": ["7s", "5c", "3c"],
            "pot": 18.0,
            "hero_to_act": False,
            "action_labels": [],
            "seats": {
                "1": {"anchor": "1", "occupied": True, "stack": 44, "name": "A"},
            },
        }
    )
    out2 = log.ingest(flop, [])
    assert any(e.event == "street_pot" and "18" in (e.action_line or "") for e in out2)
    assert any(e.event == "street_action_complete" for e in out2)


def test_tracker_emits_action_log_lines():
    tr = HandTracker()
    snap0 = snapshot_from_dom(
        {
            "ok": True,
            "board_card_count": 0,
            "pot": 8.0,
            "hero_to_act": False,
            "action_labels": [],
            "occupied_seat_count": 2,
            "seats": {
                "1": {
                    "anchor": "1",
                    "occupied": True,
                    "stack": 100.0,
                    "name": "V",
                },
                "2": {
                    "anchor": "2",
                    "occupied": True,
                    "stack": 100.0,
                    "is_hero": True,
                    "name": "cornwall",
                },
            },
        }
    )
    tr.update(snap0)
    snap1 = snapshot_from_dom(
        {
            "ok": True,
            "board_card_count": 0,
            "pot": 8.0,
            "hero_to_act": False,
            "action_labels": [],
            "occupied_seat_count": 2,
            "seats": {
                "1": {
                    "anchor": "1",
                    "occupied": True,
                    "stack": 100.0,
                    "street_bet": 4.0,
                    "name": "V",
                },
                "2": {
                    "anchor": "2",
                    "occupied": True,
                    "stack": 100.0,
                    "is_hero": True,
                    "name": "cornwall",
                },
            },
        }
    )
    _, events = tr.update(snap1)
    assert any(e.event == "action_log_line" for e in events)