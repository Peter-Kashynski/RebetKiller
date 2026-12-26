from src.decision.action import ActionKind
from src.decision.pairs_ak_strategy import decide_pairs_ak_strategy
from src.poker.hand_eval import (
    hero_top_two_pair,
    hero_two_pair_both_hole_cards,
)
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def test_two_pair_requires_both_hole_cards():
    assert hero_two_pair_both_hole_cards(
        hole_cards=["Kh", "Qd"], board_cards=["Kc", "Qh", "7s"]
    )
    assert not hero_two_pair_both_hole_cards(
        hole_cards=["Kh", "Qd"], board_cards=["Kc", "7h", "2s"]
    )
    assert not hero_two_pair_both_hole_cards(
        hole_cards=["7h", "7c"], board_cards=["7d", "2s", "9c"]
    )


def test_top_two_pair_detection():
    assert hero_top_two_pair(
        hole_cards=["Kh", "Qd"], board_cards=["Kc", "Qh", "7s"]
    )
    assert not hero_top_two_pair(
        hole_cards=["Qh", "Td"], board_cards=["Kc", "Qh", "Td"]
    )


def test_top_two_safe_flop_raises_like_set():
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=40.0,
        hero_to_act=True,
        to_call=8.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["9h", "8h"],
        board_cards=["9c", "8d", "2s"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=72.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 50
    assert "set_flop_raise_vs_bet" in act.reason


def test_top_bottom_two_pair_out_of_range_flop_not_fold_out():
    """A7o is OUT of preflop chart but top+bottom two on AJ7 must not auto-fold."""
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=20.0,
        hero_to_act=True,
        to_call=20.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Ah", "7c"],
        board_cards=["As", "Jd", "7h"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(snap)
    assert "pairs_ak_fold_out" not in act.reason
    assert act.kind != ActionKind.FOLD or "two_pair" in act.reason


def test_other_two_pair_passive_call_half_pot():
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=20.0,
        hero_to_act=True,
        to_call=9.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["7h", "6h"],
        board_cards=["Kc", "7d", "6s"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=50.0, is_hero=True)},
    )
    assert decide_pairs_ak_strategy(snap).reason == "two_pair_call_half"


def test_other_two_pair_fold_over_half_pot():
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=20.0,
        hero_to_act=True,
        to_call=12.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["7h", "6h"],
        board_cards=["Kc", "7d", "6s"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=50.0, is_hero=True)},
    )
    assert decide_pairs_ak_strategy(snap).reason == "two_pair_fold_over_half"


def test_demoted_top_two_uses_passive_line():
    """Turn overcard removes top-two status → check/call ≤ half pot, not set line."""
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=20.0,
        hero_to_act=True,
        to_call=9.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["9h", "8h"],
        board_cards=["9c", "8d", "2s", "Kh"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=50.0, is_hero=True)},
    )
    assert decide_pairs_ak_strategy(snap).reason == "two_pair_call_half"


def test_other_two_pair_scary_board_checkdown_not_half_pot():
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=20.0,
        hero_to_act=True,
        to_call=6.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["7h", "6h"],
        board_cards=["Kc", "7d", "6s"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=50.0, is_hero=True)},
    )
    # Three suits — not 4-flush yet; passive calls half pot.
    assert decide_pairs_ak_strategy(snap).reason == "two_pair_call_half"

    scary = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=24.0,
        hero_to_act=True,
        to_call=4.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["9h", "8h"],
        board_cards=["9d", "8c", "7s", "6s"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=50.0, is_hero=True)},
    )
    # Four-to-straight board — scary checkdown (≤¼ pot or boat odds on turn), not half-pot passive.
    act = decide_pairs_ak_strategy(scary)
    assert act.reason == "two_pair_scary_call_quarter"


def test_passive_river_lead_folds_to_check_raise_any_size():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=30.0,
        hero_to_act=True,
        to_call=8.0,
        hero_street_bet=10.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["7h", "6h"],
        board_cards=["Kc", "7d", "6s", "2h", "3d"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=50.0,
                street_bet=18.0,
                is_hero=False,
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=40.0, is_hero=True),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert "fold" in act.reason and "two_pair" in act.reason


def test_top_two_paired_board_passive_check():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=18.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK"],
        check_call_mode="check",
        hero_hole_cards=["9h", "8h"],
        board_cards=["9c", "8d", "3s", "3h"],
        opponent_checked=True,
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    assert decide_pairs_ak_strategy(snap).reason == "two_pair_check"