from src.decision.action import ActionKind
from src.decision.simple_preflop import (
    decide_hu_simple_preflop,
    decide_simple_8max_preflop,
)
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot
from src.strategy.simple_preflop_ranges import (
    SIMPLE_OPEN_RAISE,
    simple_facing_open_action,
    should_simple_open,
)


def test_simple_open_membership():
    assert should_simple_open(["As", "Ad"])
    assert should_simple_open(["5h", "4h"])
    assert should_simple_open(["2d", "Ad"])
    assert should_simple_open(["7c", "Ac"])
    assert should_simple_open(["Qd", "Jh"])
    assert not should_simple_open(["Td", "8d"])
    assert should_simple_open(["Qd", "Td"])
    assert not should_simple_open(["6h", "4h"])
    assert not should_simple_open(["Th", "6h"])
    assert not should_simple_open(["7h", "2d"])
    assert "54s" in SIMPLE_OPEN_RAISE
    assert "T6s" not in SIMPLE_OPEN_RAISE


def _unopened_btn_snap(cards: list[str]) -> HandSnapshot:
    seats = {
        "1": SeatSnapshot(anchor="1", occupied=True, stack=100.0, street_bet=1.0, is_hero=False),
        "2": SeatSnapshot(anchor="2", occupied=True, stack=100.0, street_bet=2.0, is_hero=False),
        "3": SeatSnapshot(anchor="3", occupied=True, stack=100.0, street_bet=0.0, is_hero=True),
    }
    return HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=cards,
        seats=seats,
        occupied_seat_count=3,
    )


def test_simple_rfi_qjo_opens():
    action = decide_simple_8max_preflop(_unopened_btn_snap(["Qd", "Jh"]))
    assert action.kind == ActionKind.RAISE
    assert "simple_rfi" in action.reason
    assert action.raise_to_bb == 3.0


def test_sb_open_3bb_blinds_only_not_4bb():
    from src.strategy.sizing import preflop_open_to_bb

    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=True,
        action_labels=["FOLD", "RAISE"],
        check_call_mode="check",
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=100.0, street_bet=2.0, is_hero=False),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=100.0, street_bet=1.0, is_hero=True),
        },
    )
    assert preflop_open_to_bb(snap, bb_size=2.0) == 3.0


def test_open_3bb_vs_4bb_over_limper():
    from src.strategy.sizing import preflop_open_to_bb

    blinds_only = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=True,
        action_labels=[],
        check_call_mode=None,
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=100.0, street_bet=1.0, is_hero=False),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=100.0, street_bet=2.0, is_hero=False),
        },
    )
    assert preflop_open_to_bb(blinds_only, bb_size=2.0) == 3.0

    with_limper = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=5.0,
        hero_to_act=True,
        action_labels=[],
        check_call_mode=None,
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=100.0, street_bet=2.0, is_hero=False),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=100.0, street_bet=2.0, is_hero=False),
            "3": SeatSnapshot(anchor="3", occupied=True, stack=100.0, street_bet=1.0, is_hero=False),
        },
    )
    assert preflop_open_to_bb(with_limper, bb_size=2.0) == 4.0


def test_facing_open_3bet_call_fold_small_open():
    assert simple_facing_open_action(["Qh", "Qs"], open_to_bb=3.0) == "3bet"
    assert simple_facing_open_action(["Ah", "Kh"], open_to_bb=4.0) == "3bet"
    assert simple_facing_open_action(["Jh", "Jd"], open_to_bb=3.0) == "call"
    assert simple_facing_open_action(["Qh", "Jh"], open_to_bb=4.0) == "call"
    assert simple_facing_open_action(["7h", "2d"], open_to_bb=3.0) == "fold"


def test_cheap_3bet_after_our_open_call_range_4bet_premium():
    from src.decision.simple_preflop import _facing_open

    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=12.0,
        hero_to_act=True,
        to_call=3.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=94.0, street_bet=6.0, is_hero=False),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=91.0, street_bet=3.0, is_hero=True),
        },
        hero_hole_cards=["Th", "Jh"],
    )
    action = _facing_open(snap, bb_size=2.0, label="CO", key="JTs")
    assert action.kind == ActionKind.CALL
    assert "simple_call_vs_3bet" in action.reason

    snap_qq = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=12.0,
        hero_to_act=True,
        to_call=3.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Qc", "Qd"],
        seats=snap.seats,
    )
    action_qq = _facing_open(snap_qq, bb_size=2.0, label="CO", key="QQ")
    assert action_qq.kind == ActionKind.RAISE
    assert action_qq.raise_pot_percent == 100


def test_facing_small_4bet_after_small_3bet_jam_qq_fold_jj():
    from src.decision.simple_preflop import _facing_open
    from src.state.hand_state import HandSnapshot
    from src.state.seat_state import SeatSnapshot

    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=20.0,
        hero_to_act=True,
        to_call=2.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Jh", "Jd"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=92.0,
                street_bet=6.0,
                folded=True,
                is_hero=False,
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, street_bet=8.0, is_hero=True),
            "3": SeatSnapshot(anchor="3", occupied=True, stack=88.0, street_bet=10.0, is_hero=False),
        },
    )
    action_jj = _facing_open(snap, bb_size=2.0, label="CO", key="JJ")
    assert action_jj.kind == ActionKind.FOLD

    snap_qq = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=20.0,
        hero_to_act=True,
        to_call=2.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Qc", "Qd"],
        seats=snap.seats,
    )
    action_qq = _facing_open(snap_qq, bb_size=2.0, label="CO", key="QQ")
    assert action_qq.kind == ActionKind.RAISE
    assert action_qq.raise_pot_percent == 100
    assert "simple_jam_vs_4bet" in action_qq.reason


def test_facing_4bet_jam_qq_fold_jj():
    from src.decision.simple_preflop import _facing_open
    from src.state.hand_state import HandSnapshot
    from src.state.seat_state import SeatSnapshot

    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=40.0,
        hero_to_act=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=80.0, street_bet=6.0, is_hero=False),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=70.0, street_bet=18.0, is_hero=True),
            "3": SeatSnapshot(anchor="3", occupied=True, stack=60.0, street_bet=45.0, is_hero=False),
        },
    )
    action = _facing_open(snap, bb_size=2.0, label="CO", key="QQ")
    assert action.kind == ActionKind.RAISE
    assert action.raise_pot_percent == 100
    assert "simple_jam_vs_4bet" in action.reason

    action_jj = _facing_open(snap, bb_size=2.0, label="CO", key="JJ")
    assert action_jj.kind == ActionKind.FOLD


def test_facing_open_unknown_size_uses_large_strategy():
    assert simple_facing_open_action(["Jh", "Jd"]) == "call"
    assert simple_facing_open_action(["Qh", "Jh"]) == "fold"


def test_facing_open_large_open_tighter_calls():
    assert simple_facing_open_action(["Jh", "Jd"], open_to_bb=5.0) == "call"
    assert simple_facing_open_action(["Ah", "Kd"], open_to_bb=6.0) == "call"
    assert simple_facing_open_action(["Qh", "Jh"], open_to_bb=5.0) == "fold"
    assert simple_facing_open_action(["5h", "4h"], open_to_bb=5.0) == "fold"
    assert simple_facing_open_action(["5h", "4h"], open_to_bb=5.0) == "fold"


def test_facing_huge_open_jam_kk_call_qq_fold_jj():
    assert simple_facing_open_action(["Ah", "Ad"], open_to_bb=15.0) == "jam"
    assert simple_facing_open_action(["Kh", "Kd"], open_to_bb=100.0) == "jam"
    assert simple_facing_open_action(["Qh", "Qs"], open_to_bb=15.0) == "call"
    assert simple_facing_open_action(["Ah", "Kh"], open_to_bb=20.0) == "call"
    assert simple_facing_open_action(["Ah", "Kd"], open_to_bb=50.0) == "call"
    assert simple_facing_open_action(["Jh", "Jd"], open_to_bb=15.0) == "fold"
    assert simple_facing_open_action(["Qh", "Qs"], open_to_bb=3.0) == "3bet"


def test_simple_call_jj_vs_open():
    seats = {
        "1": SeatSnapshot(anchor="1", occupied=True, stack=94.0, street_bet=6.0, is_hero=False),
        "2": SeatSnapshot(anchor="2", occupied=True, stack=99.0, street_bet=2.0, is_hero=True),
    }
    action = decide_hu_simple_preflop(
        HandSnapshot(
            street="preflop",
            board_card_count=0,
            pot=8.0,
            hero_to_act=True,
            action_labels=["FOLD", "CALL", "RAISE"],
            check_call_mode="call",
            hero_hole_cards=["Jh", "Jd"],
            seats=seats,
            occupied_seat_count=2,
        )
    )
    assert action.kind == ActionKind.CALL
    assert action.raise_pot_percent is None


def test_simple_3bet_qq_100pct_when_open_called():
    seats = {
        "1": SeatSnapshot(anchor="1", occupied=True, stack=90.0, street_bet=6.0, is_hero=False),
        "2": SeatSnapshot(anchor="2", occupied=True, stack=94.0, street_bet=6.0, is_hero=False),
        "3": SeatSnapshot(anchor="3", occupied=True, stack=100.0, street_bet=1.0, is_hero=False),
        "4": SeatSnapshot(anchor="4", occupied=True, stack=100.0, street_bet=2.0, is_hero=True),
    }
    action = decide_simple_8max_preflop(
        HandSnapshot(
            street="preflop",
            board_card_count=0,
            pot=14.0,
            hero_to_act=True,
            action_labels=["FOLD", "CALL", "RAISE"],
            check_call_mode="call",
            hero_hole_cards=["Qc", "Qd"],
            seats=seats,
            occupied_seat_count=4,
        )
    )
    assert action.kind == ActionKind.RAISE
    assert action.raise_pot_percent == 100


def test_bb_iso_jts_vs_limp():
    seats = {
        "1": SeatSnapshot(anchor="1", occupied=True, stack=399.0, street_bet=None, folded=True),
        "2": SeatSnapshot(anchor="2", occupied=True, stack=396.0, street_bet=2.0, is_hero=False),
        "3": SeatSnapshot(
            anchor="3", occupied=True, stack=395.0, street_bet=2.0, is_hero=True
        ),
    }
    action = decide_simple_8max_preflop(
        HandSnapshot(
            street="preflop",
            board_card_count=0,
            pot=4.0,
            hero_to_act=True,
            action_labels=["FOLD", "CHECK", "BET"],
            check_call_mode="check",
            hero_hole_cards=["Th", "Jh"],
            seats=seats,
            occupied_seat_count=3,
        )
    )
    assert action.kind == ActionKind.RAISE
    assert "simple_bb_iso_JTs" in action.reason
    assert action.raise_to_bb == 4.0


def test_simple_folds_trash_unopened():
    action = decide_simple_8max_preflop(_unopened_btn_snap(["Th", "6h"]))
    assert action.kind == ActionKind.FOLD
    assert "simple_sb_fold" in action.reason or "simple_fold" in action.reason


def test_hu_sb_opens_pair():
    seats = {
        "1": SeatSnapshot(anchor="1", occupied=True, stack=100.0, street_bet=2.0, is_hero=False),
        "2": SeatSnapshot(anchor="2", occupied=True, stack=100.0, street_bet=1.0, is_hero=True),
    }
    action = decide_hu_simple_preflop(
        HandSnapshot(
            street="preflop",
            board_card_count=0,
            pot=3.0,
            hero_to_act=True,
            action_labels=["FOLD", "RAISE"],
            check_call_mode="check",
            hero_hole_cards=["2c", "2d"],
            seats=seats,
            occupied_seat_count=2,
        )
    )
    assert action.kind == ActionKind.RAISE
    assert "simple_sb_open_22" in action.reason