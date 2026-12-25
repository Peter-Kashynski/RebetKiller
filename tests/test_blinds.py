from src.state.action_log import format_action_line
from src.state.seat_state import SeatSnapshot
from src.state.seat_tracker import SeatRosterTracker


def test_format_blind_posts():
    assert (
        format_action_line(
            seat_anchor="2",
            seat_name="cornwall",
            is_hero=True,
            kind="post_sb",
            amount=1.0,
        )
        == "You — posts SB 1"
    )
    assert (
        format_action_line(
            seat_anchor="3",
            seat_name="bobbymack",
            is_hero=False,
            kind="post_bb",
            amount=2.0,
        )
        == "bobbymack — posts BB 2"
    )


def test_seed_blinds_from_chips_in_front_on_new_hand():
    roster = SeatRosterTracker()
    roster.reset_hand()
    base = dict(
        street="preflop",
        board_count=0,
        pot=3.0,
        hero_to_act=False,
        action_labels=[],
    )
    hero = SeatSnapshot(
        "2", occupied=True, stack=127.0, street_bet=1.0, is_hero=True, name="cornwall"
    )
    villain = SeatSnapshot(
        "3", occupied=True, stack=110.0, street_bet=2.0, name="bobbymack"
    )
    btn = SeatSnapshot("1", occupied=True, stack=60.0, name="p12345")
    ev = roster.update({"1": btn, "2": hero, "3": villain}, **base)
    posts = [e for e in ev if e.event == "seat_action" and e.action_kind in ("post_sb", "post_bb")]
    assert len(posts) == 2
    kinds = {e.seat_anchor: e.action_kind for e in posts}
    assert kinds["2"] == "post_sb"
    assert kinds["3"] == "post_bb"
    # No duplicate blind lines on unchanged snapshot.
    ev2 = roster.update({"1": btn, "2": hero, "3": villain}, **base)
    assert not any(
        e.event == "seat_action" and e.action_kind in ("post_sb", "post_bb")
        for e in ev2
    )