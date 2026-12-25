from src.state.hand_state import HandSnapshot
from src.state.hand_boundary import hero_hole_key, preflop_pot_reset
from src.state.tracker import HandTracker


def _snap(**kw) -> HandSnapshot:
    base = dict(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=False,
        action_labels=[],
        check_call_mode=None,
        hero_hole_cards=[],
        seats={},
    )
    base.update(kw)
    return HandSnapshot(**base)


def test_hero_hole_key():
    assert hero_hole_key(["8h", "Jd"]) == ("8h", "Jd")
    assert hero_hole_key(["Jd", "8h"]) == ("8h", "Jd")


def test_preflop_pot_reset_detects_new_blinds_pot():
    assert preflop_pot_reset(board_count=0, dom_pot=3.0, pot_ledger=36.0)
    assert not preflop_pot_reset(board_count=3, dom_pot=3.0, pot_ledger=36.0)


def test_new_hole_cards_start_second_hand_without_board_clear():
    tr = HandTracker()
    s1, ev1 = tr.update(_snap(hero_hole_cards=["8h", "Jd"], pot=3.0))
    assert any(e.event == "hand_start" and e.hand_number == 1 for e in ev1)

    tr.update(_snap(hero_hole_cards=["8h", "Jd"], pot=36.0))
    _, ev_fold = tr.update(
        _snap(hero_hole_cards=["8h", "Jd"], pot=36.0, hero_folded=True)
    )
    assert not any(e.event == "hand_end" for e in ev_fold)

    _, ev2 = tr.update(
        _snap(
            hero_hole_cards=["5h", "3c"],
            pot=3.0,
            pot_raw=3.0,
            hero_folded=False,
        )
    )
    assert any(e.event == "hand_end" and e.hand_number == 1 for e in ev2)
    assert any(e.event == "hand_start" and e.hand_number == 2 for e in ev2)

    # Hand 2 preflop should not include hand 1 action lines.
    tr.update(_snap(hero_hole_cards=["5h", "3c"], pot=9.0))
    _, ev3 = tr.update(
        _snap(hero_hole_cards=["5h", "3c"], pot=9.0, hero_to_act=False)
    )
    complete = [
        e for e in ev3 if e.event == "street_action_complete"
    ]
    if complete:
        assert "8h" not in (complete[0].action_line or "")
        assert "fold" not in (complete[0].action_line or "").lower() or "You" in (
            complete[0].action_line or ""
        )


def test_join_mid_hand_emits_hand_start_with_note():
    tr = HandTracker()
    all_ev: list = []
    for _ in range(2):
        _, ev = tr.update(
            _snap(
                hero_hole_cards=["Kd", "2c"],
                board_card_count=4,
                street="turn",
                board_cards=["Tc", "6h", "6c", "2s"],
                pot=45.0,
            )
        )
        all_ev.extend(ev)
    assert any(e.event == "hand_start" and e.hand_number == 1 for e in all_ev)
    note = next(e for e in all_ev if e.event == "hand_start").action_line or ""
    assert "mid-hand" in note


def test_new_hole_while_stale_board_still_emits_hand_start():
    tr = HandTracker()
    tr.update(_snap(hero_hole_cards=["Kd", "2c"], pot=3.0))
    tr.update(
        _snap(
            hero_hole_cards=["Kd", "2c"],
            board_card_count=4,
            street="turn",
            board_cards=["Tc", "6h", "6c", "2s"],
            pot=67.0,
        )
    )
    _, ev = tr.update(
        _snap(
            hero_hole_cards=["Tc", "9h"],
            board_card_count=4,
            street="turn",
            board_cards=["Tc", "6h", "6c", "2s"],
            pot=3.0,
        )
    )
    assert any(e.event == "hand_end" and e.hand_number == 1 for e in ev)
    assert any(e.event == "hand_start" and e.hand_number == 2 for e in ev)


def test_phantom_board_slots_reset_to_preflop():
    """Show/muck UI: slot count 5 but no readable cards must not stick as river."""
    tr = HandTracker()
    for _ in range(3):
        tr.update(
            _snap(
                hero_hole_cards=["8h", "4h"],
                board_card_count=5,
                street="river",
                board_cards=["Ac", "Ah", "Ks", "9d", "Jc"],
            )
        )
    for _ in range(2):
        stable, _ = tr.update(
            _snap(
                hero_hole_cards=["8h", "4h"],
                board_card_count=0,
                street="preflop",
                board_cards=[],
            )
        )
    assert stable.board_card_count == 0
    assert stable.street == "preflop"
    assert stable.board_cards == []


def test_board_clear_closes_hand_without_spurious_restart():
    tr = HandTracker()
    tr.update(_snap(hero_hole_cards=["8h", "Jd"], board_card_count=0))
    for _ in range(2):
        tr.update(
            _snap(
                hero_hole_cards=["8h", "Jd"],
                board_card_count=5,
                street="river",
                board_cards=["2c", "3d", "4h", "5s", "6c"],
            )
        )
    all_ev = []
    for _ in range(2):
        _, ev = tr.update(
            _snap(hero_hole_cards=["8h", "Jd"], board_card_count=0, street="preflop")
        )
        all_ev.extend(ev)
    assert any(e.event == "hand_end" for e in all_ev)
    # Same hole cards still visible — should not open a duplicate hand.
    assert not any(
        e.event == "hand_start" and e.hand_number == 2 for e in all_ev
    )