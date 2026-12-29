from src.decision.action import ActionKind
from src.decision.pairs_ak_strategy import decide_pairs_ak_strategy
from src.poker.hand_eval import (
    hero_top_third_two_pair,
    hero_top_two_pair,
    hero_two_pair_both_hole_cards,
    hero_two_pair_counterfeited,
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


def test_counterfeit_two_pair_lower_card_does_not_play():
    assert hero_two_pair_counterfeited(
        hole_cards=["10d", "4c"], board_cards=["6h", "Qh", "6d", "4h", "10c"]
    )
    assert not hero_two_pair_counterfeited(
        hole_cards=["9h", "8h"], board_cards=["9c", "8d", "3s", "3h"]
    )
    assert not hero_two_pair_counterfeited(
        hole_cards=["10d", "4c"], board_cards=["2h", "Qh", "2d", "4h", "10c"]
    )


def test_top_two_pair_detection():
    assert hero_top_two_pair(
        hole_cards=["Kh", "Qd"], board_cards=["Kc", "Qh", "7s"]
    )
    assert not hero_top_two_pair(
        hole_cards=["Qh", "Td"], board_cards=["Kc", "Qh", "Td"]
    )


def test_top_third_two_pair_detection():
    assert hero_top_third_two_pair(
        hole_cards=["Ac", "Jc"], board_cards=["Ah", "Kh", "Js", "4s"]
    )
    assert not hero_top_third_two_pair(
        hole_cards=["Kh", "Qd"], board_cards=["Kc", "Qh", "7s"]
    )
    assert not hero_top_third_two_pair(
        hole_cards=["Ah", "4c"], board_cards=["As", "Kh", "Jd", "4s"]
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
        board_cards=["Qc", "3d", "Kh", "Js"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 75
    assert act.reason == "two_pair_turn_bet_75"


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
        board_cards=["Qc", "3d", "Kh", "Js"],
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
    assert act.reason == "two_pair_turn_fold_reraise_deep"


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
                street_bet=40.0,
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
        to_call=40.0,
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
                street_bet=65.0,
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
        to_call=14.0,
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
                street_bet=24.0,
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


def test_two_pair_river_raise_33_calls_jam_up_to_25x():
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
    assert call_min.reason == "two_pair_river_call_3bet_25x"

    snap_25x = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=70.0,
        hero_to_act=True,
        to_call=30.0,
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
                street_bet=50.0,
                is_hero=False,
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=40.0, street_bet=20.0, is_hero=True
            ),
        },
    )
    call_25 = decide_pairs_ak_strategy(snap_25x)
    assert call_25.kind == ActionKind.CALL
    assert call_25.reason == "two_pair_river_call_3bet_25x"


def test_two_pair_river_raise_33_folds_to_3bet_over_25x():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=70.0,
        hero_to_act=True,
        to_call=32.0,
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
                street_bet=52.0,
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


def test_unpaired_boat_river_raises_75_vs_bet():
    """AJ on AJJ is a boat without a pocket pair: raise 75%, not 100%."""
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=16.0,
        hero_to_act=True,
        to_call=5.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Ac", "Jc"],
        board_cards=["Ah", "Kh", "Js", "4s", "Jd"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=90.0, is_hero=True
            ),
            "7": SeatSnapshot(
                anchor="7",
                occupied=True,
                stack=25.16,
                street_bet=5.0,
                is_hero=False,
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 75
    assert act.reason == "unpaired_boat_river_raise_75"


def test_unpaired_boat_river_4bets_100_vs_3bet():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=107.0,
        pot_displayed=16.0,
        hero_to_act=True,
        to_call=29.0,
        hero_street_bet=31.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Ac", "Jc"],
        board_cards=["Ah", "Kh", "Js", "4s", "Jd"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=59.0,
                street_bet=31.0,
                is_hero=True,
            ),
            "7": SeatSnapshot(
                anchor="7",
                occupied=True,
                stack=10.0,
                street_bet=60.0,
                is_hero=False,
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 100
    assert act.reason == "unpaired_boat_river_4bet_100"


def test_unpaired_boat_river_reraises_75_when_our_bet_is_raised():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=58.0,
        pot_displayed=16.0,
        hero_to_act=True,
        to_call=18.0,
        hero_street_bet=12.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Ac", "Jc"],
        board_cards=["Ah", "Kh", "Js", "4s", "Jd"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=78.0,
                street_bet=12.0,
                is_hero=True,
            ),
            "7": SeatSnapshot(
                anchor="7",
                occupied=True,
                stack=18.16,
                street_bet=30.0,
                is_hero=False,
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 75
    assert act.reason == "unpaired_boat_river_raise_75"


def test_pocket_set_boat_river_still_raises_100_vs_bet():
    """AA on AJJ keeps the set/pocket boat 100% river raise."""
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=16.0,
        hero_to_act=True,
        to_call=5.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Ac", "Ad"],
        board_cards=["Ah", "Kh", "Js", "4s", "Jd"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=90.0, is_hero=True
            ),
            "7": SeatSnapshot(
                anchor="7",
                occupied=True,
                stack=25.16,
                street_bet=5.0,
                is_hero=False,
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind != ActionKind.FOLD
    assert "unpaired_boat" not in act.reason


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


def test_top_two_paired_board_turn_barrels_75():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=18.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["9h", "8h"],
        board_cards=["9c", "8d", "3s", "3h"],
        opponent_checked=True,
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 75
    assert act.reason == "two_pair_turn_bet_75"


def test_weak_two_pair_river_calls_raise_up_to_225x():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=40.0,
        hero_to_act=True,
        to_call=12.5,
        hero_street_bet=10.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["7h", "6h"],
        board_cards=["Ac", "7d", "6s", "Kc", "3h"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=40.0, street_bet=22.5, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=40.0, street_bet=10.0, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "two_pair_river_call_raise_225x"


def test_weak_two_pair_river_folds_raise_over_225x():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=40.0,
        hero_to_act=True,
        to_call=14.0,
        hero_street_bet=10.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["7h", "6h"],
        board_cards=["Ac", "7d", "6s", "Kc", "3h"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=40.0, street_bet=24.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=40.0, street_bet=10.0, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "two_pair_fold_3bet"


def _turn_two_pair_reraise_snap(
    *,
    hole: list[str],
    board: list[str],
    pot: float,
    hero_bet: float,
    villain_bet: float,
    villain_stack: float,
) -> HandSnapshot:
    return HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=pot,
        hero_to_act=True,
        to_call=villain_bet - hero_bet,
        hero_street_bet=hero_bet,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=hole,
        board_cards=board,
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=villain_stack,
                street_bet=villain_bet,
                is_hero=False,
            ),
            "2": SeatSnapshot(
                anchor="2",
                occupied=True,
                stack=40.0,
                street_bet=hero_bet,
                is_hero=True,
            ),
        },
    )


def test_aj_on_akj4_turn_barrels_75_when_flush_misses():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=16.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=True,
        hero_hole_cards=["Ac", "Jc"],
        board_cards=["Ah", "Kh", "Js", "4s"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=90.0, is_hero=True),
            "7": SeatSnapshot(
                anchor="7", occupied=True, stack=30.16, checked=True, is_hero=False
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 75
    assert act.reason == "two_pair_turn_bet_75"


def test_weak_two_pair_turn_barrels_75_when_flush_misses():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=20.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=True,
        hero_hole_cards=["7h", "6h"],
        board_cards=["Kc", "7d", "6s", "2h"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 75
    assert act.reason == "two_pair_turn_bet_75"


def test_two_pair_turn_checks_when_flush_completes():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=16.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=True,
        hero_hole_cards=["Ac", "Jc"],
        board_cards=["Ah", "Kh", "Js", "2h"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CHECK
    assert "two_pair_flush" in act.reason


def test_counterfeit_two_pair_river_checks_and_folds():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=20.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=False,
        premium_top_set_flop_line="check_check",
        turn_street_check_through=True,
        hero_hole_cards=["10d", "4c"],
        board_cards=["6h", "Qh", "6d", "4h", "10c"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=40.0, is_hero=False),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CHECK
    assert act.reason == "pairs_ak_check_out"

    facing = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=20.0,
        hero_to_act=True,
        to_call=10.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        premium_top_set_flop_line="check_check",
        turn_street_check_through=True,
        hero_hole_cards=["10d", "4c"],
        board_cards=["6h", "Qh", "6d", "4h", "10c"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=40.0, street_bet=10.0, is_hero=False
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True),
        },
    )
    fold = decide_pairs_ak_strategy(facing)
    assert fold.kind == ActionKind.FOLD
    assert fold.reason == "pairs_ak_fold_out"


def test_aq_second_pair_river_checks_and_folds_after_turn_checks_through():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=20.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=False,
        turn_street_check_through=True,
        hero_hole_cards=["Ah", "Qd"],
        board_cards=["Qh", "7c", "Kd", "2s", "9h"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=40.0, is_hero=False),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CHECK
    assert act.reason == "aqo_passive_river_check"

    facing = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=20.0,
        hero_to_act=True,
        to_call=10.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        turn_street_check_through=True,
        hero_hole_cards=["Ah", "Qd"],
        board_cards=["Qh", "7c", "Kd", "2s", "9h"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=40.0, street_bet=10.0, is_hero=False
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True),
        },
    )
    fold = decide_pairs_ak_strategy(facing)
    assert fold.kind == ActionKind.FOLD
    assert fold.reason == "aqo_passive_river_fold"


def test_paired_two_pair_river_leads_after_turn_checks_through():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=20.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=False,
        turn_street_check_through=True,
        hero_hole_cards=["9h", "8h"],
        board_cards=["9c", "8d", "3s", "3h", "2c"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=40.0, is_hero=False),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 50
    assert act.reason == "delay_lead_river_bet_50"


def test_weak_two_pair_four_way_turn_still_checks():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=20.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=True,
        hero_hole_cards=["7h", "6h"],
        board_cards=["Kc", "7d", "6s", "2h"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=40.0, is_hero=False),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True),
            "3": SeatSnapshot(anchor="3", occupied=True, stack=40.0, is_hero=False),
            "4": SeatSnapshot(anchor="4", occupied=True, stack=40.0, is_hero=False),
        },
    )
    assert decide_pairs_ak_strategy(snap).reason == "two_pair_check"


def test_two_pair_turn_jams_reraise_under_half_pot_behind():
    snap = _turn_two_pair_reraise_snap(
        hole=["7h", "6h"],
        board=["Kc", "7d", "6s", "2h"],
        pot=40.0,
        hero_bet=15.0,
        villain_bet=35.0,
        villain_stack=19.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 100
    assert act.reason == "two_pair_turn_jam_reraise_short"


def test_top_two_turn_raises_100_reraise_half_to_pot_behind():
    snap = _turn_two_pair_reraise_snap(
        hole=["Kh", "Qd"],
        board=["Kc", "Qh", "7s", "2d"],
        pot=40.0,
        hero_bet=15.0,
        villain_bet=35.0,
        villain_stack=30.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 100
    assert act.reason == "two_pair_turn_raise_100_reraise"


def test_top_third_turn_raises_100_reraise_half_to_pot_behind():
    snap = _turn_two_pair_reraise_snap(
        hole=["Ac", "Jc"],
        board=["Ah", "Kh", "Js", "4s"],
        pot=40.0,
        hero_bet=15.0,
        villain_bet=35.0,
        villain_stack=30.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 100
    assert act.reason == "two_pair_turn_raise_100_reraise"


def test_weak_two_pair_turn_folds_reraise_half_to_pot_behind():
    snap = _turn_two_pair_reraise_snap(
        hole=["7h", "6h"],
        board=["Kc", "7d", "6s", "2h"],
        pot=40.0,
        hero_bet=15.0,
        villain_bet=35.0,
        villain_stack=30.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "two_pair_turn_fold_reraise_weak"


def test_top_two_turn_folds_reraise_over_pot_behind():
    snap = _turn_two_pair_reraise_snap(
        hole=["Kh", "Qd"],
        board=["Kc", "Qh", "7s", "2d"],
        pot=40.0,
        hero_bet=15.0,
        villain_bet=35.0,
        villain_stack=41.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "two_pair_turn_fold_reraise_deep"