from src.state.hand_state import HandSnapshot
from src.state.tracker import HandTracker


def _snap(**kw) -> HandSnapshot:
    base = dict(
        street="flop",
        board_card_count=3,
        pot=12.0,
        hero_to_act=False,
        action_labels=[],
        check_call_mode=None,
    )
    base.update(kw)
    return HandSnapshot(**base)


def test_pot_ledger_ignores_flicker_down():
    tr = HandTracker()
    tr.update(_snap(pot=24.0))
    snap, _ = tr.update(_snap(pot=24.0))
    assert snap.pot == 24.0
    snap, _ = tr.update(_snap(pot=96.0))
    snap, _ = tr.update(_snap(pot=96.0))
    assert snap.pot == 96.0
    snap, _ = tr.update(_snap(pot=48.0))
    assert snap.pot == 96.0


def test_pot_ledger_resets_on_new_hand():
    tr = HandTracker()
    tr.update(_snap(pot=48.0, board_card_count=5, hero_hole_cards=["Ah", "Kd"]))
    for _ in range(5):
        snap, _ = tr.update(
            _snap(
                pot=3.0,
                board_card_count=0,
                street="preflop",
                hero_hole_cards=["Qs", "Qh"],
            )
        )
    assert snap.pot == 3.0