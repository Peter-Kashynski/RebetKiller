from src.decision.action import ActionKind
from src.decision.check_down import decide_check_down
from src.state.hand_state import HandSnapshot


def test_waits_when_not_hero_turn():
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=10.0,
        hero_to_act=False,
        action_labels=[],
        check_call_mode=None,
    )
    action = decide_check_down(snap)
    assert action.kind == ActionKind.NONE


def test_checks_when_ocr_sees_check():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=20.0,
        hero_to_act=True,
        action_labels=["CHECK", "FOLD", "BET"],
        check_call_mode="check",
    )
    action = decide_check_down(snap)
    assert action.kind == ActionKind.CHECK


def test_calls_when_facing_bet():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=39.0,
        hero_to_act=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
    )
    action = decide_check_down(snap)
    assert action.kind == ActionKind.CALL