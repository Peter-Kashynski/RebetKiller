from src.decision.action import ActionKind
from src.decision.pair_strategy import decide_pair_strategy
from src.state.hand_state import HandSnapshot


def _snap(**kwargs) -> HandSnapshot:
    base = dict(
        street="flop",
        board_card_count=3,
        pot=20.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["Kc", "9h"],
        board_cards=["9s", "2d", "Jc"],
        bet_presets=["50%"],
    )
    base.update(kwargs)
    return HandSnapshot(**base)


def test_pair_bets_half_pot_when_checked_to():
    action = decide_pair_strategy(_snap())
    assert action.kind == ActionKind.BET_HALF_POT


def test_pair_bets_when_only_fold_check_labels():
    action = decide_pair_strategy(
        _snap(action_labels=["FOLD", "CHECK"], bet_presets=[])
    )
    assert action.kind == ActionKind.BET_HALF_POT


def test_pair_calls_facing_bet():
    action = decide_pair_strategy(
        _snap(action_labels=["FOLD", "CALL", "RAISE"], check_call_mode="call")
    )
    assert action.kind == ActionKind.CALL


def test_weak_check():
    action = decide_pair_strategy(
        _snap(hero_hole_cards=["2c", "3h"], board_cards=["9s", "Kd", "Jc"])
    )
    assert action.kind == ActionKind.CHECK


def test_preflop_calls_trash_facing_raise():
    action = decide_pair_strategy(
        _snap(
            street="preflop",
            board_card_count=0,
            board_cards=[],
            hero_hole_cards=["2c", "7h"],
            action_labels=["FOLD", "CALL", "RAISE"],
            check_call_mode="call",
        )
    )
    assert action.kind == ActionKind.CALL
    assert action.reason == "preflop_call_any"


def test_preflop_checks_when_free():
    action = decide_pair_strategy(
        _snap(
            street="preflop",
            board_card_count=0,
            board_cards=[],
            hero_hole_cards=["Ah", "Kd"],
            action_labels=["FOLD", "CHECK", "BET"],
            check_call_mode="check",
        )
    )
    assert action.kind == ActionKind.CHECK
    assert action.reason == "preflop_check"


def test_weak_fold_to_bet():
    action = decide_pair_strategy(
        _snap(
            hero_hole_cards=["2c", "3h"],
            board_cards=["9s", "Kd", "Jc"],
            action_labels=["FOLD", "CALL", "RAISE"],
            check_call_mode="call",
        )
    )
    assert action.kind == ActionKind.FOLD