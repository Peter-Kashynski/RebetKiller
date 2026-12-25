from src.decision.action import ActionKind
from src.decision.hu_preflop import decide_hu_preflop, is_heads_up
from src.poker.hole_cards import hole_cards_key
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def test_hole_key():
    assert hole_cards_key(["Ah", "Kd"]) == "AKo"
    assert hole_cards_key(["4h", "4c"]) == "44"


def _hu_snap(**kwargs) -> HandSnapshot:
    seats = {
        "1": SeatSnapshot(
            anchor="1",
            occupied=True,
            stack=100.0,
            street_bet=2.0,
            is_hero=False,
            name="v",
        ),
        "2": SeatSnapshot(
            anchor="2",
            occupied=True,
            stack=100.0,
            street_bet=1.0,
            is_hero=True,
            name="hero",
        ),
    }
    base = dict(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="check",
        hero_hole_cards=["Ah", "Kd"],
        board_cards=[],
        seats=seats,
        occupied_seat_count=2,
    )
    base.update(kwargs)
    return HandSnapshot(**base)


def test_is_heads_up():
    assert is_heads_up(_hu_snap())


def test_sb_open_raise():
    action = decide_hu_preflop(_hu_snap())
    assert action.kind == ActionKind.RAISE
    assert "hu_sb_open" in action.reason


def test_sb_complete_to_bb_raises_not_limp():
    """CALL UI when completing SB to BB is not an open — raise-or-fold only."""
    action = decide_hu_preflop(
        _hu_snap(
            hero_hole_cards=["Ac", "9c"],
            check_call_mode="call",
            action_labels=["FOLD", "CALL", "RAISE"],
        )
    )
    assert action.kind == ActionKind.RAISE
    assert "hu_sb_open_A9s" in action.reason


def test_sb_fold_trash():
    action = decide_hu_preflop(
        _hu_snap(hero_hole_cards=["2h", "7c"], action_labels=["FOLD", "RAISE"])
    )
    assert action.kind == ActionKind.FOLD


def test_bb_defend_vs_sb_open():
    seats = {
        "1": SeatSnapshot(anchor="1", occupied=True, stack=94.0, street_bet=6.0, is_hero=False),
        "2": SeatSnapshot(anchor="2", occupied=True, stack=99.0, street_bet=2.0, is_hero=True),
    }
    # 99 is a 3-bet in BB vs SB chart.
    action = decide_hu_preflop(
        HandSnapshot(
            street="preflop",
            board_card_count=0,
            pot=8.0,
            hero_to_act=True,
            action_labels=["FOLD", "CALL", "RAISE"],
            check_call_mode="call",
            hero_hole_cards=["9h", "9c"],
            seats=seats,
            occupied_seat_count=2,
        )
    )
    assert action.kind == ActionKind.RAISE
    assert "hu_bb_3bet_99" in action.reason


def test_bb_defend_a7o_vs_sb_open():
    seats = {
        "1": SeatSnapshot(anchor="1", occupied=True, stack=94.0, street_bet=6.0, is_hero=False),
        "2": SeatSnapshot(anchor="2", occupied=True, stack=99.0, street_bet=2.0, is_hero=True),
    }
    action = decide_hu_preflop(
        HandSnapshot(
            street="preflop",
            board_card_count=0,
            pot=8.0,
            hero_to_act=True,
            action_labels=["FOLD", "CALL", "RAISE"],
            check_call_mode="call",
            hero_hole_cards=["Ah", "7d"],
            seats=seats,
            occupied_seat_count=2,
        )
    )
    assert action.kind == ActionKind.CALL
    assert "hu_bb_call_A7o" in action.reason