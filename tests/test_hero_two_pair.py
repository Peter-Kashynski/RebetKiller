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


def test_weak_two_pair_limped_flop_pot_lead():
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=24.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["7h", "6h"],
        board_cards=["Kc", "7d", "6s"],
        preflop_raiser_anchor=None,
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 100
    assert act.reason == "two_pair_flop_limped_bet"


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


def test_demoted_top_two_turn_facing_bet_calls():
    """Turn overcard removes top-two status → still just call a turn bet."""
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
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "two_pair_turn_call"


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


def test_two_pair_flop_checked_through_turn_leads_75():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=20.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=True,
        premium_top_set_flop_line="check_check",
        hero_hole_cards=["Jd", "Kc"],
        board_cards=["Qc", "3h", "Kh", "Jh"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 75
    assert act.reason == "two_pair_delay_turn_bet_75"


def test_two_pair_flop_checked_through_turn_folds_to_raise():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=40.0,
        hero_to_act=True,
        to_call=20.0,
        hero_street_bet=15.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        premium_top_set_flop_line="check_check",
        hero_hole_cards=["Jd", "Kc"],
        board_cards=["Qc", "3h", "Kh", "Jh"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=50.0,
                street_bet=35.0,
                is_hero=False,
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=40.0, street_bet=15.0, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "two_pair_delay_fold_raise"


def test_two_pair_turn_checked_river_bets_75_pot():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=30.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=True,
        turn_street_check_through=True,
        hero_hole_cards=["9h", "8h"],
        board_cards=["9c", "8d", "2s", "3h", "4d"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 75
    assert act.reason == "two_pair_delay_river_bet_75"


def test_two_pair_turn_checked_river_folds_to_raise():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=40.0,
        hero_to_act=True,
        to_call=20.0,
        hero_street_bet=15.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        turn_street_check_through=True,
        hero_hole_cards=["9h", "8h"],
        board_cards=["9c", "8d", "2s", "3h", "4d"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=50.0,
                street_bet=35.0,
                is_hero=False,
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=40.0, street_bet=15.0, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "two_pair_delay_fold_raise"


def test_two_pair_after_turn_75_river_bets_50_and_folds_to_raise():
    snap_bet = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=50.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=True,
        premium_top_set_flop_line="check_check",
        hero_turn_wager_line="bet_called",
        hero_hole_cards=["Jd", "Kc"],
        board_cards=["Qc", "3h", "Kh", "Jh", "2d"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(snap_bet)
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 50
    assert act.reason == "two_pair_delay_river_bet_50"

    snap_fold = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=70.0,
        hero_to_act=True,
        to_call=30.0,
        hero_street_bet=25.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        premium_top_set_flop_line="check_check",
        hero_turn_wager_line="bet_called",
        hero_hole_cards=["Jd", "Kc"],
        board_cards=["Qc", "3h", "Kh", "Jh", "2d"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=50.0,
                street_bet=55.0,
                is_hero=False,
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=40.0, street_bet=25.0, is_hero=True
            ),
        },
    )
    fold = decide_pairs_ak_strategy(snap_fold)
    assert fold.kind == ActionKind.FOLD
    assert fold.reason == "two_pair_delay_fold_raise"


def test_two_pair_turn_checked_river_facing_bet_lte_75_pot():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=40.0,
        hero_to_act=True,
        to_call=20.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        turn_street_check_through=True,
        hero_hole_cards=["9h", "8h"],
        board_cards=["9c", "8d", "2s", "3h", "4d"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=50.0,
                street_bet=20.0,
                is_hero=False,
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=50.0, is_hero=True),
        },
    )
    assert decide_pairs_ak_strategy(snap).reason == "two_pair_delay_call_vs_bet_75"

    snap_fold = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=40.0,
        hero_to_act=True,
        to_call=35.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        turn_street_check_through=True,
        hero_hole_cards=["9h", "8h"],
        board_cards=["9c", "8d", "2s", "3h", "4d"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=50.0,
                street_bet=35.0,
                is_hero=False,
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=50.0, is_hero=True),
        },
    )
    assert decide_pairs_ak_strategy(snap_fold).reason == "two_pair_delay_fold_vs_bet_over_75"


def test_two_pair_flop_checked_through_scary_turn_still_checkdown():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=20.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=True,
        premium_top_set_flop_line="check_check",
        hero_hole_cards=["9h", "8h"],
        board_cards=["9d", "8c", "7s", "6s"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CHECK
    assert "two_pair_scary" in act.reason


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


def _river_two_pair_after_check_snap(*, to_call: float, pot: float = 40.0) -> HandSnapshot:
    return HandSnapshot(
        street="river",
        board_card_count=5,
        pot=pot,
        hero_to_act=True,
        to_call=to_call,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_checked=True,
        hero_hole_cards=["Jd", "Kc"],
        board_cards=["Qc", "3h", "Kh", "Jh", "8s"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=50.0,
                street_bet=to_call,
                is_hero=False,
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=50.0, is_hero=True),
        },
    )


def test_two_pair_river_check_calls_75_pot():
    snap = _river_two_pair_after_check_snap(to_call=30.0, pot=40.0)
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "two_pair_river_check_call_75"


def test_two_pair_river_check_folds_over_75_pot():
    snap = _river_two_pair_after_check_snap(to_call=35.0, pot=40.0)
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "two_pair_river_check_fold_over_75"


def test_two_pair_river_check_folds_to_7x_jam():
    snap = _river_two_pair_after_check_snap(to_call=71.76, pot=79.9)
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "two_pair_river_check_fold_over_75"


def test_two_pair_turn_facing_bet_calls_any_size():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=20.0,
        hero_to_act=True,
        to_call=18.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Kh", "Qd"],
        board_cards=["Kc", "Qh", "7s", "2d"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=50.0,
                street_bet=18.0,
                is_hero=False,
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=50.0, is_hero=True),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "two_pair_turn_call"


def test_two_pair_river_small_bet_raises_33():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=40.0,
        hero_to_act=True,
        to_call=12.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Kh", "Qd"],
        board_cards=["Kc", "Qh", "7s", "2d", "3c"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=50.0,
                street_bet=12.0,
                is_hero=False,
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=50.0, is_hero=True),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 33
    assert act.reason == "two_pair_river_raise_33"


def test_two_pair_river_raise_33_calls_jam_up_to_15x():
    snap_minjam = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=53.0,
        hero_to_act=True,
        to_call=1.0,
        hero_street_bet=20.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["Kh", "Qd"],
        board_cards=["Kc", "Qh", "7s", "2d", "3c"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=0.0,
                street_bet=21.0,
                is_hero=False,
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=40.0, street_bet=20.0, is_hero=True
            ),
        },
    )
    call_min = decide_pairs_ak_strategy(snap_minjam)
    assert call_min.kind == ActionKind.CALL
    assert call_min.reason == "two_pair_river_call_3bet_15x"

    snap_15x = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=70.0,
        hero_to_act=True,
        to_call=10.0,
        hero_street_bet=20.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        turn_street_check_through=True,
        hero_hole_cards=["Kh", "Qd"],
        board_cards=["Kc", "Qh", "7s", "2d", "3c"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=20.0,
                street_bet=30.0,
                is_hero=False,
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=40.0, street_bet=20.0, is_hero=True
            ),
        },
    )
    call_15 = decide_pairs_ak_strategy(snap_15x)
    assert call_15.kind == ActionKind.CALL
    assert call_15.reason == "two_pair_river_call_3bet_15x"


def test_two_pair_river_raise_33_folds_to_3bet_over_15x():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=70.0,
        hero_to_act=True,
        to_call=28.0,
        hero_street_bet=20.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Kh", "Qd"],
        board_cards=["Kc", "Qh", "7s", "2d", "3c"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=40.0,
                street_bet=48.0,
                is_hero=False,
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=40.0, street_bet=20.0, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "two_pair_fold_3bet"


def test_two_pair_river_check_small_bet_raises_33():
    snap = _river_two_pair_after_check_snap(to_call=12.0, pot=40.0)
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 33
    assert act.reason == "two_pair_river_raise_33"


def test_top_two_river_facing_bet_without_check_still_raises():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=40.0,
        hero_to_act=True,
        to_call=20.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_checked=False,
        hero_hole_cards=["Kh", "Qd"],
        board_cards=["Kc", "Qh", "7s", "2d", "3c"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=50.0,
                street_bet=20.0,
                is_hero=False,
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=50.0, is_hero=True),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert "set_river_raise_vs_aggression" in act.reason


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