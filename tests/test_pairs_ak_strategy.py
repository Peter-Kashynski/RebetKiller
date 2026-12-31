from src.decision.action import ActionKind
from src.decision.pairs_ak_strategy import (
    decide_pairs_ak_strategy,
    small_pair_preflop_call_ok,
    speculative_flush_draw_call_ok,
    suited_connector_preflop_call_ok,
)
from src.poker.hand_eval import (
    _straight_out_creates_four_liner_without_nut,
    connector_straight_draw_qualifies,
    flush_draw_hit_probability,
    hero_two_card_straight,
    hero_one_card_straight,
    hero_nut_straight,
    hero_bottom_end_one_card_straight,
    speculative_combo_draw_outs,
    straight_draw_outs,
)
from src.decision.pairs_ak_strategy import (
    bb_limped_spec_shape,
    speculative_spec_draw_call_ok,
)
from src.strategy.pairs_ak_ranges import SUITED_ACES, SUITED_CONNECTORS, SPECULATIVE_SUITED
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot
from src.strategy.pairs_ak_ranges import HandBucket, classify_hand


def test_classify_buckets():
    assert classify_hand(["7h", "7c"])[0] == HandBucket.SMALL_PAIR
    assert classify_hand(["Qh", "Qs"])[0] == HandBucket.PREMIUM_PAIR
    assert classify_hand(["Ah", "Kh"])[0] == HandBucket.AK
    assert classify_hand(["5h", "4h"])[0] == HandBucket.SUITED_CONNECTOR
    assert classify_hand(["Ah", "5h"])[0] == HandBucket.SUITED_CONNECTOR
    assert classify_hand(["Ad", "Kh"])[0] == HandBucket.AK
    assert "54s" in SUITED_CONNECTORS
    assert "A5s" in SUITED_ACES and "A5s" in SPECULATIVE_SUITED
    assert "43s" not in SUITED_CONNECTORS
    assert classify_hand(["Ah", "Qd"])[0] == HandBucket.AQO
    assert classify_hand(["Ah", "Qh"])[0] == HandBucket.AQO
    assert "AQs" not in SPECULATIVE_SUITED
    assert classify_hand(["9h", "2c"])[0] == HandBucket.OUT


def test_set_mine_implied_odds():
    good = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=20.0,
        hero_to_act=True,
        to_call=6.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["5h", "5d"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=100.0, street_bet=12.0, is_hero=False),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, street_bet=2.0, is_hero=True),
        },
    )
    assert small_pair_preflop_call_ok(good)

    bad = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=10.0,
        hero_to_act=True,
        to_call=6.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["5h", "5d"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=50.0, street_bet=12.0, is_hero=False),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, street_bet=2.0, is_hero=True),
        },
    )
    assert not small_pair_preflop_call_ok(bad)


def test_set_mine_implied_odds_counts_players_yet_to_act():
    """Non-folded stacks count even if they have not put money in yet."""
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=10.0,
        hero_to_act=True,
        to_call=6.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["5h", "5d"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=50.0, street_bet=12.0, is_hero=False),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, street_bet=2.0, is_hero=True),
            "3": SeatSnapshot(anchor="3", occupied=True, stack=80.0, street_bet=0.0, is_hero=False),
            "4": SeatSnapshot(anchor="4", occupied=True, stack=80.0, street_bet=0.0, is_hero=False),
        },
    )
    assert small_pair_preflop_call_ok(snap)


def test_suited_connector_needs_20x_implied():
    # pool = 20+6+50 = 76; 6*20=120 -> fold connectors; 6*12=72 -> call pairs
    assert not suited_connector_preflop_call_ok(
        HandSnapshot(
            street="preflop",
            board_card_count=0,
            pot=20.0,
            hero_to_act=True,
            to_call=6.0,
            action_labels=["FOLD", "CALL"],
            check_call_mode="call",
            hero_hole_cards=["5h", "4h"],
            seats={
                "1": SeatSnapshot(
                    anchor="1", occupied=True, stack=50.0, street_bet=12.0, is_hero=False
                ),
                "2": SeatSnapshot(
                    anchor="2", occupied=True, stack=90.0, street_bet=2.0, is_hero=True
                ),
            },
        )
    )
    assert small_pair_preflop_call_ok(
        HandSnapshot(
            street="preflop",
            board_card_count=0,
            pot=20.0,
            hero_to_act=True,
            to_call=6.0,
            action_labels=["FOLD", "CALL"],
            check_call_mode="call",
            hero_hole_cards=["5h", "5d"],
            seats={
                "1": SeatSnapshot(
                    anchor="1", occupied=True, stack=100.0, street_bet=12.0, is_hero=False
                ),
                "2": SeatSnapshot(
                    anchor="2", occupied=True, stack=90.0, street_bet=2.0, is_hero=True
                ),
            },
        )
    )


def test_suited_connector_calls_deep_enough():
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=20.0,
        hero_to_act=True,
        to_call=6.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["8h", "7h"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=200.0, street_bet=12.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=90.0, street_bet=2.0, is_hero=True
            ),
        },
    )
    assert suited_connector_preflop_call_ok(snap)
    action = decide_pairs_ak_strategy(snap)
    assert action.kind == ActionKind.CALL
    assert "suited_connector_call_spec_odds" in action.reason


def test_suited_connector_folds_shallow_vs_raise():
    action = decide_pairs_ak_strategy(
        HandSnapshot(
            street="preflop",
            board_card_count=0,
            pot=10.0,
            hero_to_act=True,
            to_call=6.0,
            action_labels=["FOLD", "CALL"],
            check_call_mode="call",
            hero_hole_cards=["6h", "5h"],
            seats={
                "1": SeatSnapshot(
                    anchor="1", occupied=True, stack=50.0, street_bet=12.0, is_hero=False
                ),
                "2": SeatSnapshot(
                    anchor="2", occupied=True, stack=90.0, street_bet=2.0, is_hero=True
                ),
            },
        )
    )
    assert action.kind == ActionKind.FOLD


def test_small_pair_folds_bad_odds():
    action = decide_pairs_ak_strategy(
        HandSnapshot(
            street="preflop",
            board_card_count=0,
            pot=10.0,
            hero_to_act=True,
            to_call=6.0,
            action_labels=["FOLD", "CALL"],
            check_call_mode="call",
            hero_hole_cards=["5h", "5d"],
            seats={
                "1": SeatSnapshot(anchor="1", occupied=True, stack=50.0, street_bet=12.0, is_hero=False),
                "2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, street_bet=2.0, is_hero=True),
            },
        )
    )
    assert action.kind == ActionKind.FOLD


def test_out_of_range_fold_preflop():
    action = decide_pairs_ak_strategy(
        HandSnapshot(
            street="preflop",
            board_card_count=0,
            pot=8.0,
            hero_to_act=True,
            to_call=4.0,
            action_labels=["FOLD", "CALL"],
            check_call_mode="call",
            hero_hole_cards=["9h", "2c"],
            seats={
                "2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, street_bet=2.0, is_hero=True),
            },
        )
    )
    assert action.kind == ActionKind.FOLD


def test_premium_top_set_flop_check_vs_bet():
    limped_bet = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=24.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["Qh", "Qs"],
        board_cards=["Qd", "5s", "2c"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    lead = decide_pairs_ak_strategy(limped_bet)
    assert lead.kind == ActionKind.BET_POT_PERCENT
    assert lead.raise_pot_percent == 100
    assert "premium_top_set_flop_limped_bet" in lead.reason

    check = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=24.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK"],
        check_call_mode="check",
        hero_hole_cards=["Qh", "Qs"],
        board_cards=["Qd", "5s", "2c"],
        preflop_raiser_anchor="3",
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    flop_check = decide_pairs_ak_strategy(check)
    assert flop_check.kind == ActionKind.CHECK
    assert "premium_top_set_flop_check" in flop_check.reason

    vs_bet = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=32.0,
        hero_to_act=True,
        to_call=8.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Qh", "Qs"],
        board_cards=["Qd", "5s", "2c"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=72.0, is_hero=True)},
    )
    call = decide_pairs_ak_strategy(vs_bet)
    assert call.kind == ActionKind.CALL
    assert "premium_top_set_flop_call" in call.reason


def test_premium_top_set_turn_after_flop_call_checks():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=48.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK"],
        check_call_mode="check",
        hero_hole_cards=["Qh", "Qs"],
        board_cards=["Qd", "5s", "2c", "3h"],
        premium_top_set_flop_line="called",
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=70.0, is_hero=True)},
    )
    turn_check = decide_pairs_ak_strategy(snap)
    assert turn_check.kind == ActionKind.CHECK
    assert "premium_top_set_turn_check" in turn_check.reason


def test_premium_top_set_turn_bet_after_flop_check_through():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=24.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["Qh", "Qs"],
        board_cards=["Qd", "5s", "2c", "3h"],
        premium_top_set_flop_line="check_check",
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    bet = decide_pairs_ak_strategy(snap)
    assert bet.kind == ActionKind.BET_POT_PERCENT
    assert bet.raise_pot_percent == 33


def test_premium_top_set_turn_overcard_bets_75():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=24.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["Qh", "Qs"],
        board_cards=["Qd", "5s", "2c", "Kh"],
        premium_top_set_flop_line="check_check",
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    bet = decide_pairs_ak_strategy(snap)
    assert bet.kind == ActionKind.BET_POT_PERCENT
    assert bet.raise_pot_percent == 75


def test_premium_overcard_set_bets_33_and_xr_100():
    bet = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=24.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["Qh", "Qs"],
        board_cards=["Qd", "2s", "Kc"],
        preflop_raiser_anchor="1",
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    lead = decide_pairs_ak_strategy(bet)
    assert lead.kind == ActionKind.BET_POT_PERCENT
    assert lead.raise_pot_percent == 33
    assert "premium_set_oc" in lead.reason

    xr = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=48.0,
        hero_to_act=True,
        to_call=12.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Qh", "Qs"],
        board_cards=["Qd", "2s", "Kc", "7h"],
        hero_street_bet=8.0,
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=60.0, street_bet=20.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=60.0, street_bet=8.0, is_hero=True
            ),
        },
    )
    raise_act = decide_pairs_ak_strategy(xr)
    assert raise_act.kind == ActionKind.RAISE
    assert raise_act.raise_pot_percent == 100


def test_premium_top_set_xr_75():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=60.0,
        hero_to_act=True,
        to_call=15.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Qh", "Qs"],
        board_cards=["Qd", "5s", "2c", "3h", "4d"],
        hero_street_bet=10.0,
        premium_top_set_flop_line="check_check",
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=50.0, street_bet=25.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=50.0, street_bet=10.0, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 75


def test_set_flop_check_then_raise():
    snap_lead = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=24.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["7h", "7c"],
        board_cards=["7d", "2s", "9c"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    limped = decide_pairs_ak_strategy(snap_lead)
    assert limped.kind == ActionKind.BET_POT_PERCENT
    assert limped.raise_pot_percent == 100
    assert "set_flop_limped_bet" in limped.reason

    snap_turn_after_flop_bet = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=48.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["4s", "4h"],
        board_cards=["4d", "Kc", "Js", "5h"],
        premium_top_set_flop_line="bet",
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    turn_after_flop_bet = decide_pairs_ak_strategy(snap_turn_after_flop_bet)
    assert turn_after_flop_bet.kind == ActionKind.BET_POT_PERCENT
    assert turn_after_flop_bet.raise_pot_percent == 75
    assert "set_turn_bet" in turn_after_flop_bet.reason

    snap_turn_check_through = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=12.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["4s", "4h"],
        board_cards=["4d", "Kc", "Js", "5h"],
        premium_top_set_flop_line="check_check",
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    turn_check_through = decide_pairs_ak_strategy(snap_turn_check_through)
    assert turn_check_through.kind == ActionKind.BET_POT_PERCENT
    assert turn_check_through.raise_pot_percent == 75
    assert "set_turn_bet" in turn_check_through.reason

    snap_check = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=24.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK"],
        check_call_mode="check",
        hero_hole_cards=["7h", "7c"],
        board_cards=["7d", "2s", "9c"],
        preflop_raiser_anchor="1",
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    assert decide_pairs_ak_strategy(snap_check).kind == ActionKind.CHECK

    snap_raise = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=40.0,
        hero_to_act=True,
        to_call=8.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["7h", "7c"],
        board_cards=["7d", "2s", "9c"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=72.0, is_hero=True)},
    )
    action = decide_pairs_ak_strategy(snap_raise)
    assert action.kind == ActionKind.RAISE
    assert action.raise_pot_percent == 50


def test_set_turn_jam_falls_back_to_bet_when_no_raise_button():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=80.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["9h", "9s"],
        board_cards=["6h", "8d", "9d", "Js"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=70.0, is_hero=True)},
    )
    action = decide_pairs_ak_strategy(snap)
    assert action.kind == ActionKind.BET_POT_PERCENT
    assert action.raise_pot_percent == 100
    assert "set_turn_jam_bet" in action.reason


def test_set_river_bet_75_raise_100_facing_bet():
    snap_bet = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=40.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["4h", "4c"],
        board_cards=["Jh", "Qs", "7c", "4s", "8d"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=60.0, is_hero=True)},
    )
    action_bet = decide_pairs_ak_strategy(snap_bet)
    assert action_bet.kind == ActionKind.BET_POT_PERCENT
    assert action_bet.raise_pot_percent == 75

    snap_raise = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=80.0,
        hero_to_act=True,
        to_call=20.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["4h", "4c"],
        board_cards=["Jh", "Qs", "7c", "4s", "8d"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=40.0, is_hero=True)},
    )
    action_raise = decide_pairs_ak_strategy(snap_raise)
    assert action_raise.kind == ActionKind.RAISE
    assert action_raise.raise_pot_percent == 100


def test_ako_3bets_vs_open_not_flat_call():
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=10.0,
        hero_to_act=True,
        to_call=4.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["As", "Kc"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=90.0, street_bet=6.0, is_hero=False),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=94.0, street_bet=2.0, is_hero=True),
            "3": SeatSnapshot(anchor="3", occupied=True, stack=100.0, street_bet=2.0, is_hero=False),
        },
        occupied_seat_count=3,
    )
    action = decide_pairs_ak_strategy(snap)
    assert action.kind == ActionKind.RAISE
    assert action.raise_pot_percent == 75
    assert "pairs_ak_3bet_vs_open_AKo" in action.reason


def test_aa_jam_100_vs_4bet_after_3bet_two_active_tiers():
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=55.0,
        hero_to_act=True,
        to_call=27.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Ad", "Ah"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=40.0, street_bet=45.0, is_hero=False),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=55.0, street_bet=18.0, is_hero=True),
            "3": SeatSnapshot(anchor="3", occupied=True, stack=98.0, street_bet=2.0, is_hero=False),
        },
        occupied_seat_count=3,
    )
    action = decide_pairs_ak_strategy(snap)
    assert action.kind == ActionKind.RAISE
    assert action.raise_pot_percent == 100
    assert "pairs_ak_jam_vs_4bet_AA" in action.reason


def test_ak_jam_75_vs_3bet_after_open():
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=30.0,
        hero_to_act=True,
        to_call=15.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["As", "Kc"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=70.0, street_bet=22.0, is_hero=False),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=85.0, street_bet=7.0, is_hero=True),
            "3": SeatSnapshot(anchor="3", occupied=True, stack=100.0, street_bet=2.0, is_hero=False),
        },
        occupied_seat_count=3,
    )
    action = decide_pairs_ak_strategy(snap)
    assert action.kind == ActionKind.RAISE
    assert action.raise_pot_percent == 75
    assert "pairs_ak_jam_vs_" in action.reason


def test_aa_jam_100_vs_3bet_after_open():
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=24.0,
        hero_to_act=True,
        to_call=12.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Ad", "Ah"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=80.0, street_bet=18.0, is_hero=False),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=88.0, street_bet=6.0, is_hero=True),
            "3": SeatSnapshot(anchor="3", occupied=True, stack=100.0, street_bet=2.0, is_hero=False),
        },
        occupied_seat_count=3,
    )
    action = decide_pairs_ak_strategy(snap)
    assert action.kind == ActionKind.RAISE
    assert action.raise_pot_percent == 100
    assert action.raise_pot_percent == 100
    assert "pairs_ak_jam_vs_" in action.reason


def test_ak_value_calls_when_facing_shove_no_raise_button():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=120.0,
        hero_to_act=True,
        to_call=40.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["Ah", "Kd"],
        board_cards=["8d", "As", "7d", "2c", "3h"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=35.0, is_hero=True)},
    )
    action = decide_pairs_ak_strategy(snap)
    assert action.kind == ActionKind.CALL
    assert "ak_raise_value_call" in action.reason


def test_straight_outs_drop_four_liner_non_nut_end():
    # 76 on T98: only a 5 helps; not modeled as OESD (ten already on board)
    assert straight_draw_outs(hole_cards=["7h", "6h"], board_cards=["9d", "8c", "Th"]) == 0
    # 89 on 678: both ends still good (T does not put four-in-a-row on the board)
    assert straight_draw_outs(hole_cards=["8h", "9h"], board_cards=["6d", "7c", "8s"]) == 8
    assert _straight_out_creates_four_liner_without_nut(
        hole_cards=["7h", "6h"], board_cards=["9d", "8c", "Th"], completing_rank=11
    )
    assert not _straight_out_creates_four_liner_without_nut(
        hole_cards=["8h", "9h"], board_cards=["6d", "7c", "8s"], completing_rank=10
    )


def test_bb_limped_offsuit_connector_uses_spec_postflop():
    assert bb_limped_spec_shape(["9h", "8d"])
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=12.0,
        hero_to_act=True,
        to_call=4.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["9h", "8d"],
        board_cards=["6d", "7c", "2s"],
        hero_bb_limped_pot=True,
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=80.0, street_bet=4.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=90.0, street_bet=0.0, is_hero=True
            ),
        },
    )
    assert decide_pairs_ak_strategy(snap).kind == ActionKind.CALL


def test_bb_limped_gapped_offsuit_out_of_spec_shape():
    assert not bb_limped_spec_shape(["Kh", "2d"])
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=12.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK"],
        check_call_mode="check",
        hero_hole_cards=["Kh", "2d"],
        board_cards=["6d", "7c", "2s"],
        hero_bb_limped_pot=True,
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, is_hero=True)},
    )
    assert decide_pairs_ak_strategy(snap).kind == ActionKind.CHECK


def test_straight_draw_oesd_only_not_gutshot():
    assert straight_draw_outs(hole_cards=["6h", "5h"], board_cards=["9d", "8c", "Td"]) == 0
    oesd = straight_draw_outs(hole_cards=["7h", "6h"], board_cards=["8d", "5c", "Th"])
    assert oesd == 8


def test_out_of_range_gutshot_calls_with_implied_odds():
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=12.0,
        hero_to_act=True,
        to_call=4.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["7h", "9d"],
        board_cards=["Js", "8h", "2h"],
        hero_saw_flop=True,
        hero_defended_as_bb=True,
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=100.0, street_bet=4.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=90.0, street_bet=0.0, is_hero=True
            ),
        },
    )
    assert speculative_spec_draw_call_ok(snap)
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert "spec_draw_call_implied" in act.reason


def test_bb_defend_vs_open_gutshot_uses_spec_line():
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=14.0,
        hero_to_act=True,
        to_call=5.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["7h", "9d"],
        # 2c, not 2h: a two-tone board makes the Th a flush card and the
        # gutter 3 clean outs, which is below the price for this pot.
        board_cards=["Js", "8h", "2c"],
        hero_saw_flop=True,
        hero_defended_as_bb=True,
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=90.0, street_bet=5.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2",
                occupied=True,
                stack=85.0,
                street_bet=1.0,
                is_hero=True,
            ),
        },
    )
    assert speculative_spec_draw_call_ok(snap)
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert "spec_draw_call_implied" in act.reason


def test_spec_straight_draw_call_and_gutshot_fold():
    call_snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=10.0,
        hero_to_act=True,
        to_call=5.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["7h", "6h"],
        board_cards=["8d", "5c", "Th"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=100.0, street_bet=5.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=90.0, street_bet=0.0, is_hero=True
            ),
        },
    )
    assert speculative_spec_draw_call_ok(call_snap)
    assert decide_pairs_ak_strategy(call_snap).kind == ActionKind.CALL

    gutshot = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=10.0,
        hero_to_act=True,
        to_call=5.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["6h", "5h"],
        board_cards=["9d", "8c", "Td"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=100.0, street_bet=5.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=90.0, street_bet=0.0, is_hero=True
            ),
        },
    )
    assert decide_pairs_ak_strategy(gutshot).kind == ActionKind.FOLD


def test_pair_plus_top_of_straight_89_vs_678_not_9tj():
    assert connector_straight_draw_qualifies(
        hole_cards=["8h", "9h"], board_cards=["6d", "7c", "8s"]
    )
    assert straight_draw_outs(hole_cards=["8h", "9h"], board_cards=["6d", "7c", "8s"]) == 8
    flop_continue = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=20.0,
        hero_to_act=True,
        to_call=6.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["8h", "9h"],
        board_cards=["6d", "7c", "8s"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=80.0, street_bet=6.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=90.0, street_bet=0.0, is_hero=True
            ),
        },
    )
    assert decide_pairs_ak_strategy(flop_continue).kind == ActionKind.CALL

    assert not connector_straight_draw_qualifies(
        hole_cards=["8h", "9h"], board_cards=["9d", "Tc", "Jh"]
    )
    paired_no_top = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=20.0,
        hero_to_act=True,
        to_call=6.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["8h", "9h"],
        board_cards=["9d", "Tc", "Jh"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=80.0, street_bet=6.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=90.0, street_bet=0.0, is_hero=True
            ),
        },
    )
    assert decide_pairs_ak_strategy(paired_no_top).kind == ActionKind.FOLD


def test_four_straight_board_without_top_checkdown():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=30.0,
        hero_to_act=True,
        to_call=10.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["8h", "9h"],
        board_cards=["6d", "7c", "8s", "9d"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=60.0, street_bet=10.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=80.0, street_bet=0.0, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    # Two pair on 4-straight board uses scary check-down (not half-pot passive).
    assert "two_pair_scary" in act.reason


def test_out_of_range_river_made_straight_not_fold_out():
    """J4o is OUT preflop but K-Q-J-T-9 straight still plays."""
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=45.0,
        hero_to_act=True,
        to_call=15.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["4d", "Js"],
        board_cards=["Ks", "9s", "10c", "2s", "Qc"],
        hero_bb_limped_pot=False,
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(snap)
    assert "pairs_ak_fold_out" not in act.reason
    assert act.kind in (ActionKind.CALL, ActionKind.RAISE, ActionKind.BET_POT_PERCENT)
    assert "set_straight_3flush" not in act.reason


def test_combo_draw_counts_both_out_types():
    outs = speculative_combo_draw_outs(
        hole_cards=["7h", "6h"],
        board_cards=["8h", "5h", "2c"],
    )
    assert outs >= 15


def test_spec_made_straight_lead_and_4bet():
    lead = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=40.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["7h", "6h"],
        board_cards=["8d", "9c", "Th", "2s"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(lead)
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 50

    vs_bet = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=60.0,
        hero_to_act=True,
        to_call=20.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["7h", "6h"],
        board_cards=["8d", "9c", "Th", "2s", "3d"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=60.0, is_hero=True)},
    )
    raise_act = decide_pairs_ak_strategy(vs_bet)
    assert raise_act.kind == ActionKind.RAISE
    assert raise_act.raise_pot_percent == 50

    xr = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=100.0,
        hero_to_act=True,
        to_call=30.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["7h", "6h"],
        board_cards=["8d", "9c", "Th", "2s", "3d"],
        hero_street_bet=20.0,
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=50.0, street_bet=50.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=50.0, street_bet=20.0, is_hero=True
            ),
        },
    )
    jam = decide_pairs_ak_strategy(xr)
    assert jam.kind == ActionKind.RAISE
    assert jam.raise_pot_percent == 100


def test_spec_straight_scary_4flush_checkdown():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=50.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK"],
        check_call_mode="check",
        hero_hole_cards=["7h", "6h"],
        board_cards=["8s", "9s", "Ts", "2s", "3d"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=70.0, is_hero=True)},
    )
    chk = decide_pairs_ak_strategy(snap)
    assert chk.kind == ActionKind.CHECK
    assert "spec_straight_scary" in chk.reason


def test_flush_draw_equity_and_strictness():
    p2 = flush_draw_hit_probability(cards_to_come=2, outs=9)
    assert 0.34 < p2 < 0.36
    p1 = flush_draw_hit_probability(cards_to_come=1, outs=8)
    assert abs(p1 - 8 / 46) < 0.001
    p_flop = flush_draw_hit_probability(cards_to_come=1, outs=9, unseen=47)
    assert abs(p_flop - 9 / 47) < 0.001


def test_spec_flush_draw_call_needs_1_5x_break_even_pool():
    base = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=10.0,
        hero_to_act=True,
        to_call=5.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["9h", "8h"],
        board_cards=["Ah", "Kh", "2c"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=30.0, street_bet=5.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=90.0, street_bet=0.0, is_hero=True
            ),
        },
    )
    # One-street flop: 9/47 outs. pool=10+5+30=45; min≈5/(9/47)*1.5≈39.2 → call
    assert speculative_flush_draw_call_ok(base)

    shallow = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=10.0,
        hero_to_act=True,
        to_call=5.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["9h", "8h"],
        board_cards=["Ah", "Kh", "2c"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=4.0, street_bet=5.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=90.0, street_bet=0.0, is_hero=True
            ),
        },
    )
    # pool=19 < ~39.2 → fold
    assert not speculative_flush_draw_call_ok(shallow)


def test_spec_flush_draw_postflop_call_and_fold():
    call_snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=10.0,
        hero_to_act=True,
        to_call=5.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["9h", "8h"],
        board_cards=["Ah", "Kh", "2c"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=100.0, street_bet=5.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=90.0, street_bet=0.0, is_hero=True
            ),
        },
    )
    assert decide_pairs_ak_strategy(call_snap).kind == ActionKind.CALL

    fold_snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=10.0,
        hero_to_act=True,
        to_call=5.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["9h", "8h"],
        board_cards=["Ah", "Kh", "2c"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=4.0, street_bet=5.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=90.0, street_bet=0.0, is_hero=True
            ),
        },
    )
    assert decide_pairs_ak_strategy(fold_snap).kind == ActionKind.FOLD


def test_87s_on_249ts_folds_to_bet():
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=20.0,
        hero_to_act=True,
        to_call=10.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["8h", "7h"],
        board_cards=["2c", "4d", "9s"],
        seats={
            "2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, is_hero=True),
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=80.0, street_bet=10.0, is_hero=False
            ),
        },
    )
    assert decide_pairs_ak_strategy(snap).kind == ActionKind.FOLD


def test_spec_flush_turn_pot_limped_flop_check_through():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=12.0,
        hero_to_act=True,
        to_call=0.0,
        opponent_checked=True,
        preflop_raiser_anchor=None,
        premium_top_set_flop_line="check_check",
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["9h", "8h"],
        board_cards=["2h", "5h", "Kd", "3h"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 100
    assert "spec_flush_turn" in act.reason


def test_spec_made_flush_ace_on_4fl_raises_33_vs_bet():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=40.0,
        hero_to_act=True,
        to_call=20.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Ah", "5h"],
        board_cards=["Kh", "9h", "2h", "3h"],
        seats={
            "2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True),
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=60.0, street_bet=20.0, is_hero=False
            ),
        },
    )
    action = decide_pairs_ak_strategy(snap)
    assert action.kind == ActionKind.RAISE
    assert action.raise_pot_percent == 33


def test_spec_k_4fl_calls_small_shove_folds_raise_and_big_shove():
    small_shove = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=90.0,
        hero_to_act=True,
        to_call=25.0,
        hero_street_bet=0.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["Kh", "Qh"],
        board_cards=["Ah", "9h", "5h", "2h", "3c"],
        seats={
            "2": SeatSnapshot(anchor="2", occupied=True, stack=25.0, is_hero=True),
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=0.0, street_bet=25.0, is_hero=False
            ),
        },
    )
    assert decide_pairs_ak_strategy(small_shove).kind == ActionKind.CALL

    big_shove = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=50.0,
        hero_to_act=True,
        to_call=40.0,
        hero_street_bet=0.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["Kh", "Qh"],
        board_cards=["Ah", "9h", "5h", "2h", "3c"],
        seats={
            "2": SeatSnapshot(anchor="2", occupied=True, stack=40.0, is_hero=True),
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=0.0, street_bet=40.0, is_hero=False
            ),
        },
    )
    assert decide_pairs_ak_strategy(big_shove).kind == ActionKind.FOLD

    small_xr = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=40.0,
        hero_to_act=True,
        to_call=5.0,
        hero_street_bet=20.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["Kh", "Qh"],
        board_cards=["Jh", "7h", "2h"],
        seats={
            "2": SeatSnapshot(anchor="2", occupied=True, stack=5.0, is_hero=True),
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=0.0, street_bet=25.0, is_hero=False
            ),
        },
    )
    assert decide_pairs_ak_strategy(small_xr).kind == ActionKind.CALL

    big_xr = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=40.0,
        hero_to_act=True,
        to_call=30.0,
        hero_street_bet=20.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["Kh", "Qh"],
        board_cards=["Jh", "7h", "2h"],
        seats={
            "2": SeatSnapshot(anchor="2", occupied=True, stack=30.0, is_hero=True),
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=0.0, street_bet=50.0, is_hero=False
            ),
        },
    )
    big_xr_act = decide_pairs_ak_strategy(big_xr)
    assert big_xr_act.kind == ActionKind.CALL
    assert big_xr_act.reason == "spec_flush_xr_75_call"


def test_spec_sf_call_down_folds_overbet():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=50.0,
        hero_to_act=True,
        to_call=60.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["Kh", "Qh"],
        board_cards=["Jh", "Th", "9h", "8h", "3c"],
        seats={
            "2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True),
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=40.0, street_bet=60.0, is_hero=False
            ),
        },
    )
    assert decide_pairs_ak_strategy(snap).kind == ActionKind.FOLD


def test_qq_jam_100_hu_facing_3bet_after_open_to_6():
    """DOM had only 6+10 posted; BB must not be inferred as 10."""
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=16.0,
        hero_to_act=True,
        to_call=4.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_street_bet=6.0,
        hero_hole_cards=["Qd", "Qh"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=199.0, street_bet=10.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=185.0, street_bet=6.0, is_hero=True
            ),
        },
        occupied_seat_count=2,
        bet_presets=["33%", "50%", "75%", "100%"],
    )
    from src.poker.position_8max import infer_bb_size

    assert infer_bb_size(snap) < 4.0
    action = decide_pairs_ak_strategy(snap)
    assert action.kind == ActionKind.RAISE
    assert action.raise_pot_percent == 100
    assert "pairs_ak_jam_vs_" in action.reason


def test_ak_air_check_fold():
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=20.0,
        hero_to_act=True,
        to_call=5.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["Ah", "Kd"],
        board_cards=["2s", "3d", "8c"],
        seats={
            "2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, is_hero=True),
            "4": SeatSnapshot(anchor="4", occupied=True, stack=90.0),
            "5": SeatSnapshot(anchor="5", occupied=True, stack=90.0),
        },
    )
    assert decide_pairs_ak_strategy(snap).kind == ActionKind.FOLD


def _hu_ak_seats():
    return {
        "2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, is_hero=True),
        "4": SeatSnapshot(anchor="4", occupied=True, stack=90.0),
    }


def test_ak_hu_miss_flop_check():
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=12.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK"],
        check_call_mode="check",
        hero_hole_cards=["Ah", "Kd"],
        board_cards=["2s", "3d", "8c"],
        seats=_hu_ak_seats(),
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CHECK
    assert act.reason == "ak_hu_miss_flop_check"


def test_ak_hu_ip_delay_turn_half_pot():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=12.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=True,
        premium_top_set_flop_line="check_check",
        hero_hole_cards=["Ah", "Kd"],
        board_cards=["2s", "3d", "8c", "9h"],
        seats=_hu_ak_seats(),
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 50
    assert act.reason == "ak_hu_ip_delay_turn_bet"


def test_ak_hu_oop_delay_turn_after_checked_flop_ako():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=7.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=False,
        premium_top_set_flop_line="check_check",
        hero_hole_cards=["Kc", "Ah"],
        board_cards=["8c", "10h", "4s", "2c"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=21.5, is_hero=True),
            "7": SeatSnapshot(anchor="7", occupied=True, stack=4.13),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 50
    assert act.reason == "ak_hu_oop_delay_turn_bet"


def test_ak_hu_oop_delay_turn_half_pot():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=12.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=False,
        premium_top_set_flop_line="check_check",
        hero_hole_cards=["Ah", "Kd"],
        board_cards=["2s", "3d", "8c", "9h"],
        seats=_hu_ak_seats(),
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 50
    assert act.reason == "ak_hu_oop_delay_turn_bet"


def test_ak_hu_miss_fold_to_turn_lead():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=18.0,
        hero_to_act=True,
        to_call=6.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        premium_top_set_flop_line="check_check",
        hero_hole_cards=["Ah", "Kd"],
        board_cards=["2s", "3d", "8c", "9h"],
        seats=_hu_ak_seats(),
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "ak_hu_miss_fold_to_aggression"


def test_ak_hu_pair_on_turn_uses_value_line():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=20.0,
        hero_to_act=True,
        to_call=8.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        opponent_checked=True,
        premium_top_set_flop_line="check_check",
        hero_hole_cards=["Ah", "Kd"],
        board_cards=["2s", "Ad", "8c", "9h"],
        seats=_hu_ak_seats(),
    )
    act = decide_pairs_ak_strategy(snap)
    assert "ak_hu_ip_delay" not in act.reason
    assert act.kind != ActionKind.FOLD or "ak_air" not in act.reason


def test_ak_hu_oop_river_check():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=24.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK"],
        check_call_mode="check",
        opponent_checked=False,
        premium_top_set_flop_line="check_check",
        hero_hole_cards=["Ah", "Kd"],
        board_cards=["2s", "3d", "8c", "9h", "Jc"],
        seats=_hu_ak_seats(),
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CHECK
    assert act.reason == "ak_hu_oop_delay_river_check"

    can_bet = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=24.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=False,
        premium_top_set_flop_line="check_check",
        turn_street_check_through=True,
        hero_hole_cards=["Ah", "Kd"],
        board_cards=["2s", "3d", "8c", "9h", "Jc"],
        seats=_hu_ak_seats(),
    )
    still = decide_pairs_ak_strategy(can_bet)
    assert still.kind == ActionKind.CHECK
    assert still.reason == "ak_hu_oop_delay_river_check"


def test_mine_pair_overpair_limped_flop_lead_turn_river():
    flop = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=18.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["8h", "8c"],
        board_cards=["7d", "5s", "2c"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(flop)
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 100
    assert "mine_overpair_flop_limped_bet" in act.reason

    turn = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=36.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=True,
        hero_hole_cards=["8h", "8c"],
        board_cards=["7d", "5s", "2c", "3h"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=70.0, is_hero=True)},
    )
    act_t = decide_pairs_ak_strategy(turn)
    assert act_t.kind == ActionKind.BET_POT_PERCENT
    assert act_t.raise_pot_percent == 50

    river = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=60.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=True,
        hero_hole_cards=["8h", "8c"],
        board_cards=["7d", "5s", "2c", "3h", "4d"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=50.0, is_hero=True)},
    )
    act_r = decide_pairs_ak_strategy(river)
    assert act_r.kind == ActionKind.BET_POT_PERCENT
    assert act_r.raise_pot_percent == 50


def test_mine_pair_overpair_limped_flop_call_half_fold_over_half():
    vs_bet = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=24.0,
        hero_to_act=True,
        to_call=6.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["8h", "8c"],
        board_cards=["7d", "5s", "2c"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=70.0, street_bet=6.0, is_hero=False
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=70.0, is_hero=True),
        },
    )
    act = decide_pairs_ak_strategy(vs_bet)
    assert act.kind == ActionKind.CALL
    assert act.reason == "mine_overpair_flop_call_half"

    over_half = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=24.0,
        hero_to_act=True,
        to_call=13.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["8h", "8c"],
        board_cards=["7d", "5s", "2c"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=70.0, street_bet=13.0, is_hero=False
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=70.0, is_hero=True),
        },
    )
    over_act = decide_pairs_ak_strategy(over_half)
    assert over_act.kind == ActionKind.FOLD
    assert over_act.reason == "mine_overpair_flop_fold_over_half"

    three_bet = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=48.0,
        hero_to_act=True,
        to_call=18.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["8h", "8c"],
        board_cards=["7d", "5s", "2c"],
        hero_street_bet=12.0,
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=50.0, street_bet=30.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=50.0, street_bet=12.0, is_hero=True
            ),
        },
    )
    three_act = decide_pairs_ak_strategy(three_bet)
    assert three_act.kind == ActionKind.FOLD
    assert three_act.reason == "mine_overpair_fold_raise"

    turn_half = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=30.0,
        hero_to_act=True,
        to_call=10.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["8h", "8c"],
        board_cards=["7d", "5s", "2c", "3h"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=60.0, street_bet=10.0, is_hero=False
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=60.0, is_hero=True),
        },
    )
    turn_act = decide_pairs_ak_strategy(turn_half)
    assert turn_act.kind == ActionKind.CALL
    assert turn_act.reason == "mine_overpair_turn_call_half"

    turn_big = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=30.0,
        hero_to_act=True,
        to_call=16.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["8h", "8c"],
        board_cards=["7d", "5s", "2c", "3h"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=60.0, street_bet=16.0, is_hero=False
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=60.0, is_hero=True),
        },
    )
    turn_big_act = decide_pairs_ak_strategy(turn_big)
    assert turn_big_act.kind == ActionKind.FOLD
    assert turn_big_act.reason == "mine_overpair_turn_fold_over_half"


def test_mine_pair_overpair_raised_pot_check_xr_and_pfr_check_bet():
    check = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=24.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK"],
        check_call_mode="check",
        hero_hole_cards=["8h", "8c"],
        board_cards=["7d", "5s", "2c"],
        preflop_raiser_anchor="1",
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=80.0, street_bet=0.0, is_hero=False
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True),
        },
    )
    assert decide_pairs_ak_strategy(check).kind == ActionKind.CHECK

    xr = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=32.0,
        hero_to_act=True,
        to_call=8.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["8h", "8c"],
        board_cards=["7d", "5s", "2c"],
        preflop_raiser_anchor="1",
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=72.0, street_bet=8.0, is_hero=False
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=72.0, is_hero=True),
        },
    )
    act = decide_pairs_ak_strategy(xr)
    assert act.kind == ActionKind.CALL
    assert act.reason == "mine_overpair_flop_call_half"

    pfr_check = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=24.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["8h", "8c"],
        board_cards=["7d", "5s", "2c"],
        preflop_raiser_anchor="1",
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=80.0,
                checked=True,
                is_hero=False,
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=80.0, is_hero=True),
        },
    )
    bet = decide_pairs_ak_strategy(pfr_check)
    assert bet.kind == ActionKind.BET_POT_PERCENT
    assert bet.raise_pot_percent == 50


def test_mine_pair_overpair_demoted_on_overcard_and_trivial_river_call():
    demoted = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=24.0,
        hero_to_act=True,
        to_call=8.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["8h", "8c"],
        board_cards=["7d", "5s", "2c", "Kh"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=70.0, is_hero=True)},
    )
    assert decide_pairs_ak_strategy(demoted).kind == ActionKind.FOLD
    assert decide_pairs_ak_strategy(demoted).reason == "mine_overpair_lost_fold_any_bet"

    demoted_small = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=30.0,
        hero_to_act=True,
        to_call=5.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["8h", "8c"],
        board_cards=["7d", "5s", "2c", "Kh"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=100.0, street_bet=5.0),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, is_hero=True),
        },
    )
    demoted_small_act = decide_pairs_ak_strategy(demoted_small)
    assert demoted_small_act.kind == ActionKind.FOLD
    assert demoted_small_act.reason == "mine_overpair_lost_fold_any_bet"

    deep = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=30.0,
        hero_to_act=True,
        to_call=5.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["2d", "2h"],
        board_cards=["Qh", "5h", "Td"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=100.0, street_bet=5.0),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, is_hero=True),
        },
    )
    deep_act = decide_pairs_ak_strategy(deep)
    assert deep_act.kind == ActionKind.CALL
    assert deep_act.reason == "mine_pair_demoted_call_set_odds"

    too_big = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=30.0,
        hero_to_act=True,
        to_call=12.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["2d", "2h"],
        board_cards=["Qh", "5h", "Td"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=80.0, street_bet=12.0),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, is_hero=True),
        },
    )
    too_big_act = decide_pairs_ak_strategy(too_big)
    assert too_big_act.kind == ActionKind.FOLD
    assert too_big_act.reason == "mine_pair_demoted_fold_set_odds"

    paired_turn = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=9.0,
        hero_to_act=True,
        to_call=4.5,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["3s", "3h"],
        board_cards=["2c", "6s", "7c", "7h"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=34.18, street_bet=4.5, is_hero=False
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=30.39, is_hero=True),
            "3": SeatSnapshot(anchor="3", occupied=True, stack=27.5, is_hero=False),
        },
    )
    paired_act = decide_pairs_ak_strategy(paired_turn)
    assert paired_act.kind == ActionKind.FOLD
    assert paired_act.reason == "mine_pair_demoted_fold_set_odds"

    river = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=40.0,
        hero_to_act=True,
        to_call=4.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["2d", "2h"],
        board_cards=["Qh", "5h", "Td", "3c", "8s"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=80.0, street_bet=4.0),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, is_hero=True),
        },
    )
    river_act = decide_pairs_ak_strategy(river)
    assert river_act.kind == ActionKind.FOLD
    assert river_act.reason == "mine_pair_demoted_fold_set_odds"

    one_line_flop = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=10.0,
        hero_to_act=True,
        to_call=3.3,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["9c", "9h"],
        board_cards=["Td", "Js", "Qh"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=100.0, street_bet=3.3),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, is_hero=True),
        },
    )
    one_line_flop_act = decide_pairs_ak_strategy(one_line_flop)
    assert one_line_flop_act.kind == ActionKind.FOLD
    assert one_line_flop_act.reason == "mine_pair_demoted_fold_set_odds"

    dirty_straight = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=30.0,
        hero_to_act=True,
        to_call=5.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["5h", "5d"],
        board_cards=["6s", "7d", "8c", "9h"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=100.0, street_bet=5.0),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, is_hero=True),
        },
    )
    dirty_straight_act = decide_pairs_ak_strategy(dirty_straight)
    assert dirty_straight_act.kind == ActionKind.FOLD
    assert dirty_straight_act.reason == "one_card_straight_bottom_fold"

    dirty_flush = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=30.0,
        hero_to_act=True,
        to_call=5.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["5c", "5d"],
        board_cards=["Ah", "Kh", "Qh", "Jh"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=100.0, street_bet=5.0),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, is_hero=True),
        },
    )
    dirty_flush_act = decide_pairs_ak_strategy(dirty_flush)
    assert dirty_flush_act.kind == ActionKind.CALL
    assert dirty_flush_act.reason == "mine_pair_demoted_call_set_odds"

    trivial = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=40.0,
        hero_to_act=True,
        to_call=1.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["8h", "8c"],
        board_cards=["7d", "5s", "2c", "3h", "4d"],
        hero_street_bet=10.0,
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=50.0, street_bet=11.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=50.0, street_bet=10.0, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(trivial)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "mine_overpair_fold_raise"


def test_mine_pair_overpair_turn_river_half_pot_and_fold_raise():
    turn_bet = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=36.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=True,
        hero_hole_cards=["Th", "Td"],
        board_cards=["5h", "6h", "3s", "2c"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=70.0, is_hero=True)},
    )
    turn_lead = decide_pairs_ak_strategy(turn_bet)
    assert turn_lead.kind == ActionKind.BET_POT_PERCENT
    assert turn_lead.raise_pot_percent == 50

    turn_raise = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=54.0,
        hero_to_act=True,
        to_call=18.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Th", "Td"],
        board_cards=["5h", "6h", "3s", "2c"],
        hero_street_bet=18.0,
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=50.0, street_bet=36.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=50.0, street_bet=18.0, is_hero=True
            ),
        },
    )
    turn_raise_act = decide_pairs_ak_strategy(turn_raise)
    assert turn_raise_act.kind == ActionKind.FOLD
    assert turn_raise_act.reason == "mine_overpair_fold_raise"

    river_half = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=40.0,
        hero_to_act=True,
        to_call=20.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["Th", "Td"],
        board_cards=["5h", "6h", "3s", "2c", "9d"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=50.0, street_bet=20.0, is_hero=False
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=50.0, is_hero=True),
        },
    )
    river_call = decide_pairs_ak_strategy(river_half)
    assert river_call.kind == ActionKind.CALL
    assert river_call.reason == "mine_overpair_river_call_half"

    river_big = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=40.0,
        hero_to_act=True,
        to_call=21.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["Th", "Td"],
        board_cards=["5h", "6h", "3s", "2c", "9d"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=50.0, street_bet=21.0, is_hero=False
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=50.0, is_hero=True),
        },
    )
    river_fold = decide_pairs_ak_strategy(river_big)
    assert river_fold.kind == ActionKind.FOLD
    assert river_fold.reason == "mine_overpair_river_fold_over_half"

    river_checked = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=40.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        opponent_checked=True,
        hero_hole_cards=["Th", "Td"],
        board_cards=["5h", "6h", "3s", "2c", "9d"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=50.0, is_hero=True)},
    )
    river_lead = decide_pairs_ak_strategy(river_checked)
    assert river_lead.kind == ActionKind.BET_POT_PERCENT
    assert river_lead.raise_pot_percent == 50

    river_overcard = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=40.0,
        hero_to_act=True,
        to_call=8.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["Th", "Td"],
        board_cards=["5h", "6h", "3s", "2c", "Kd"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=50.0, street_bet=8.0, is_hero=False
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=50.0, is_hero=True),
        },
    )
    overcard_act = decide_pairs_ak_strategy(river_overcard)
    assert overcard_act.kind == ActionKind.FOLD
    assert overcard_act.reason == "mine_overpair_lost_fold_any_bet"


def test_aqo_bb_raises_over_limps():
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=1.5,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["Ac", "Qh"],
        hero_street_bet=0.5,
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=30.5, street_bet=0.5, is_hero=False
            ),
            "6": SeatSnapshot(
                anchor="6", occupied=True, stack=99.0, street_bet=0.5, is_hero=False
            ),
            "7": SeatSnapshot(
                anchor="7",
                occupied=True,
                stack=122.5,
                street_bet=0.5,
                is_hero=True,
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert "open" in act.reason


def test_aqs_opens_unopened():
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=True,
        action_labels=["FOLD", "RAISE"],
        check_call_mode=None,
        hero_hole_cards=["Ah", "Qh"],
        seats={
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=100.0, street_bet=1.0, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert "open" in act.reason


def test_aqo_opens_unopened():
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=True,
        action_labels=["FOLD", "RAISE"],
        check_call_mode=None,
        hero_hole_cards=["Ah", "Qd"],
        seats={
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=100.0, street_bet=1.0, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert act.raise_to_bb == 3.0
    assert "open" in act.reason


def test_aqo_calls_open_not_3bet():
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=7.0,
        hero_to_act=True,
        to_call=2.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Ah", "Qd"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=98.0, street_bet=6.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=98.0, street_bet=2.0, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert "aqo_call_vs_open" in act.reason


def test_aqo_fold_big_3bet_call_small():
    call_small = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=40.0,
        hero_to_act=True,
        to_call=14.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Ah", "Qd"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=200.0,
                street_bet=20.0,
                is_hero=False,
            ),
            "2": SeatSnapshot(
                anchor="2",
                occupied=True,
                stack=200.0,
                street_bet=6.0,
                is_hero=True,
            ),
            "3": SeatSnapshot(
                anchor="3",
                occupied=True,
                stack=200.0,
                street_bet=2.0,
            ),
        },
    )
    assert decide_pairs_ak_strategy(call_small).kind == ActionKind.CALL

    fold_big = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=80.0,
        hero_to_act=True,
        to_call=34.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["Ah", "Qd"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=200.0,
                street_bet=40.0,
                is_hero=False,
            ),
            "2": SeatSnapshot(
                anchor="2",
                occupied=True,
                stack=200.0,
                street_bet=6.0,
                is_hero=True,
            ),
            "3": SeatSnapshot(
                anchor="3",
                occupied=True,
                stack=200.0,
                street_bet=2.0,
            ),
        },
    )
    assert decide_pairs_ak_strategy(fold_big).kind == ActionKind.FOLD


def test_aqo_folds_33bb_3bet_after_open_when_blinds_folded():
    """Live: open 2.4 (4bb), 3-bet to 20; folded SB/BB still show 0.3/0.6."""
    from src.poker.position_8max import infer_bb_size

    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=23.9,
        hero_to_act=True,
        to_call=17.6,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_street_bet=2.4,
        hero_hole_cards=["Ah", "Qd"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=98.82,
                street_bet=2.4,
                is_hero=True,
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=221.03, folded=True
            ),
            "3": SeatSnapshot(
                anchor="3", occupied=True, stack=98.87, street_bet=20.0
            ),
            "4": SeatSnapshot(
                anchor="4",
                occupied=True,
                stack=79.7,
                street_bet=0.3,
                folded=True,
            ),
            "5": SeatSnapshot(
                anchor="5",
                occupied=True,
                stack=97.0,
                street_bet=0.6,
                folded=True,
            ),
            "6": SeatSnapshot(
                anchor="6",
                occupied=True,
                stack=29.66,
                street_bet=0.6,
                folded=True,
            ),
        },
    )
    assert infer_bb_size(snap) == 0.6
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason.startswith("aqo_deep_fold") or "aqo_fold_vs_big_3bet" in act.reason


def test_aqo_calls_small_3bet_when_open_looks_like_bb():
    """Live: open 1.5, SB 3-bets to 3.25. Blinds gone, so 1.5 must not become the BB."""
    from src.poker.position_8max import infer_bb_size, voluntary_raise_present

    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=8.0,
        hero_to_act=True,
        to_call=1.75,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_street_bet=1.5,
        hero_hole_cards=["As", "Qs"],
        preflop_3bet=True,
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=5.48, street_bet=3.25
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=23.43, street_bet=3.25
            ),
            "4": SeatSnapshot(
                anchor="4",
                occupied=True,
                stack=22.5,
                street_bet=1.5,
                is_hero=True,
            ),
        },
    )
    assert infer_bb_size(snap) == 0.5
    assert voluntary_raise_present(snap, bb_size=0.5)
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert "aqo_call_vs_3bet" in act.reason or act.reason.startswith("aqs_connector")


def test_aqo_folds_3bet_to_20_when_blind_chips_cleared():
    from src.poker.position_8max import infer_bb_size

    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=23.9,
        hero_to_act=True,
        to_call=17.6,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_street_bet=2.4,
        hero_hole_cards=["Ah", "Qd"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=98.82,
                street_bet=2.4,
                is_hero=True,
            ),
            "3": SeatSnapshot(
                anchor="3", occupied=True, stack=98.87, street_bet=20.0
            ),
        },
    )
    assert infer_bb_size(snap) == 0.6
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason.startswith("aqo_deep_fold") or "aqo_fold_vs_big_3bet" in act.reason


def test_aqo_turn_gutshot_calls_with_implied_odds():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=1.5,
        hero_to_act=True,
        to_call=1.5,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Ac", "Qh"],
        board_cards=["Jd", "4h", "Kh", "7d"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=30.5, is_hero=False
            ),
            "6": SeatSnapshot(
                anchor="6",
                occupied=True,
                stack=97.57,
                street_bet=1.5,
                is_hero=False,
            ),
            "7": SeatSnapshot(
                anchor="7", occupied=True, stack=122.59, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert "aqo_draw_call_implied" in act.reason


def test_aqo_flop_gutshot_folds_without_one_street_implied_odds():
    """AQ gutshot vs half pot: 8.25 to win ~85 is short of one-street 12:1."""
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=16.5,
        hero_to_act=True,
        to_call=8.25,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Qd", "As"],
        board_cards=["10d", "Kh", "3d"],
        seats={
            "6": SeatSnapshot(
                anchor="6",
                occupied=True,
                stack=60.46,
                street_bet=8.25,
                is_hero=False,
            ),
            "5": SeatSnapshot(
                anchor="5", occupied=True, stack=92.0, is_hero=True
            ),
        },
    )
    assert not speculative_spec_draw_call_ok(snap)
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert "aqo_draw_fold_odds" in act.reason


def test_aqo_flop_gutshot_checks_when_free():
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=1.5,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["Ac", "Qh"],
        board_cards=["Jd", "4h", "Kh"],
        seats={
            "7": SeatSnapshot(
                anchor="7", occupied=True, stack=122.59, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CHECK
    assert "aqo_draw_check" in act.reason


def test_aqo_flop_q_with_k_folds_to_bet():
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=20.0,
        hero_to_act=True,
        to_call=10.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["Ah", "Qd"],
        board_cards=["Qh", "7c", "Kd"],
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, is_hero=True)},
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert "aqo_passive" in act.reason


def _aqo_3bet_q_snap(
    *,
    street: str,
    board: list[str],
    pot: float,
    to_call: float = 0.0,
    hero_street_bet: float = 0.0,
    villain_street_bet: float = 0.0,
    facing: bool = False,
    pfr: str = "1",
):
    board_n = {"flop": 3, "turn": 4, "river": 5}[street]
    labels = ["FOLD", "CALL", "RAISE"] if facing else ["FOLD", "CHECK", "BET"]
    return HandSnapshot(
        street=street,
        board_card_count=board_n,
        pot=pot,
        hero_to_act=True,
        to_call=to_call,
        action_labels=labels,
        check_call_mode="call" if facing else "check",
        hero_hole_cards=["Ah", "Qd"],
        board_cards=board,
        hero_street_bet=hero_street_bet,
        preflop_raiser_anchor=pfr,
        preflop_3bet=True,
        opponent_checked=not facing,
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=80.0,
                street_bet=villain_street_bet,
                is_hero=False,
            ),
            "2": SeatSnapshot(
                anchor="2",
                occupied=True,
                stack=80.0,
                street_bet=hero_street_bet,
                is_hero=True,
            ),
        },
    )


def test_aqo_3bet_caller_queen_check_call_line():
    flop_check = decide_pairs_ak_strategy(
        _aqo_3bet_q_snap(street="flop", board=["Qh", "7c", "2d"], pot=20.0)
    )
    assert flop_check.kind == ActionKind.CHECK
    assert flop_check.reason == "aqo_3bet_q_flop_check"

    flop_75 = decide_pairs_ak_strategy(
        _aqo_3bet_q_snap(
            street="flop",
            board=["Qh", "7c", "2d"],
            pot=20.0,
            to_call=15.0,
            villain_street_bet=15.0,
            facing=True,
        )
    )
    assert flop_75.kind == ActionKind.CALL
    assert flop_75.reason == "aqo_3bet_q_flop_call_75"

    flop_big = decide_pairs_ak_strategy(
        _aqo_3bet_q_snap(
            street="flop",
            board=["Qh", "7c", "2d"],
            pot=20.0,
            to_call=16.0,
            villain_street_bet=16.0,
            facing=True,
        )
    )
    assert flop_big.kind == ActionKind.FOLD
    assert flop_big.reason == "aqo_3bet_q_flop_fold_over_75"

    flop_raise = decide_pairs_ak_strategy(
        _aqo_3bet_q_snap(
            street="flop",
            board=["Qh", "7c", "2d"],
            pot=40.0,
            to_call=18.0,
            hero_street_bet=10.0,
            villain_street_bet=28.0,
            facing=True,
        )
    )
    assert flop_raise.kind == ActionKind.FOLD
    assert flop_raise.reason == "aqo_3bet_q_fold_raise"

    turn_half = decide_pairs_ak_strategy(
        _aqo_3bet_q_snap(
            street="turn",
            board=["Qh", "7c", "2d", "9s"],
            pot=30.0,
            to_call=15.0,
            villain_street_bet=15.0,
            facing=True,
        )
    )
    assert turn_half.kind == ActionKind.CALL
    assert turn_half.reason == "aqo_3bet_q_turn_call_half"

    turn_big = decide_pairs_ak_strategy(
        _aqo_3bet_q_snap(
            street="turn",
            board=["Qh", "7c", "2d", "9s"],
            pot=30.0,
            to_call=16.0,
            villain_street_bet=16.0,
            facing=True,
        )
    )
    assert turn_big.kind == ActionKind.FOLD
    assert turn_big.reason == "aqo_3bet_q_turn_fold_over_half"

    river_half = decide_pairs_ak_strategy(
        _aqo_3bet_q_snap(
            street="river",
            board=["Qh", "7c", "2d", "9s", "3c"],
            pot=40.0,
            to_call=20.0,
            villain_street_bet=20.0,
            facing=True,
        )
    )
    assert river_half.kind == ActionKind.CALL
    assert river_half.reason == "aqo_3bet_q_river_call_half"

    river_big = decide_pairs_ak_strategy(
        _aqo_3bet_q_snap(
            street="river",
            board=["Qh", "7c", "2d", "9s", "3c"],
            pot=40.0,
            to_call=21.0,
            villain_street_bet=21.0,
            facing=True,
        )
    )
    assert river_big.kind == ActionKind.FOLD
    assert river_big.reason == "aqo_3bet_q_river_fold_over_half"

    turn_king = decide_pairs_ak_strategy(
        _aqo_3bet_q_snap(
            street="turn",
            board=["Qh", "7c", "2d", "Kd"],
            pot=30.0,
            to_call=10.0,
            villain_street_bet=10.0,
            facing=True,
        )
    )
    assert "aqo_3bet_q" not in turn_king.reason

    pfr_flop = decide_pairs_ak_strategy(
        _aqo_3bet_q_snap(
            street="flop",
            board=["Qh", "7c", "2d"],
            pot=20.0,
            to_call=10.0,
            villain_street_bet=10.0,
            facing=True,
            pfr="2",
        )
    )
    assert "aqo_3bet_q" not in pfr_flop.reason
    assert pfr_flop.kind == ActionKind.RAISE


def _raised_snap(
    *,
    street: str,
    hole: list[str],
    board: list[str],
    pot: float,
    hero_bet: float,
    villain_bet: float,
    villain_stack: float,
    hero_stack: float = 80.0,
):
    board_n = {"flop": 3, "turn": 4, "river": 5}[street]
    return HandSnapshot(
        street=street,
        board_card_count=board_n,
        pot=pot,
        hero_to_act=True,
        to_call=villain_bet - hero_bet,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=hole,
        board_cards=board,
        hero_street_bet=hero_bet,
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
                stack=hero_stack,
                street_bet=hero_bet,
                is_hero=True,
            ),
        },
    )


def test_ak_pair_flop_folds_raise_when_villain_has_more_than_pot_behind():
    snap = _raised_snap(
        street="flop",
        hole=["Ah", "Kd"],
        board=["As", "7c", "2d"],
        pot=60.0,
        hero_bet=15.0,
        villain_bet=40.0,
        villain_stack=61.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "ak_fold_raise_flop_deep"


def test_ak_pair_flop_raises_when_villain_has_pot_or_less_behind():
    snap = _raised_snap(
        street="flop",
        hole=["Ah", "Kd"],
        board=["As", "7c", "2d"],
        pot=60.0,
        hero_bet=15.0,
        villain_bet=40.0,
        villain_stack=60.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 75
    assert act.reason == "ak_raise_vs_raise_flop"


def test_ak_pair_flop_still_raises_a_first_bet_when_villain_is_deep():
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=30.0,
        hero_to_act=True,
        to_call=10.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Ah", "Kd"],
        board_cards=["As", "7c", "2d"],
        hero_street_bet=0.0,
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=90.0, street_bet=10.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=90.0, street_bet=0.0, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert "ak_raise_value" in act.reason


def test_ak_pair_turn_folds_raise_when_villain_has_more_than_075_pot_behind():
    snap = _raised_snap(
        street="turn",
        hole=["Ah", "Kd"],
        board=["As", "7c", "2d", "9h"],
        pot=80.0,
        hero_bet=20.0,
        villain_bet=50.0,
        villain_stack=61.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "ak_fold_raise_turn_deep"


def test_ak_pair_turn_raises_when_villain_has_075_pot_or_less_behind():
    snap = _raised_snap(
        street="turn",
        hole=["Ah", "Kd"],
        board=["As", "7c", "2d", "9h"],
        pot=80.0,
        hero_bet=20.0,
        villain_bet=50.0,
        villain_stack=60.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 75
    assert act.reason == "ak_raise_vs_raise_turn"


def test_qq_overpair_flop_folds_raise_when_villain_deep():
    snap = _raised_snap(
        street="flop",
        hole=["Qh", "Qs"],
        board=["Jd", "7c", "2s"],
        pot=60.0,
        hero_bet=15.0,
        villain_bet=40.0,
        villain_stack=80.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "premium_fold_raise_flop_deep"


def test_kk_overpair_turn_raises_when_villain_short():
    snap = _raised_snap(
        street="turn",
        hole=["Kh", "Ks"],
        board=["Jd", "7c", "2s", "9h"],
        pot=80.0,
        hero_bet=20.0,
        villain_bet=50.0,
        villain_stack=50.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert act.reason == "premium_raise_vs_raise_turn"


def test_qq_set_flop_does_not_use_overpair_raise_fold():
    snap = _raised_snap(
        street="flop",
        hole=["Qh", "Qs"],
        board=["Qd", "7c", "2s"],
        pot=60.0,
        hero_bet=15.0,
        villain_bet=40.0,
        villain_stack=90.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind != ActionKind.FOLD
    assert "fold_raise_flop_deep" not in act.reason


def test_aq_top_pair_flop_does_not_use_ak_raise_fold():
    snap = _raised_snap(
        street="flop",
        hole=["Ah", "Qd"],
        board=["As", "7c", "2d"],
        pot=60.0,
        hero_bet=15.0,
        villain_bet=40.0,
        villain_stack=90.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert "fold_raise_flop_deep" not in act.reason
    assert act.kind == ActionKind.RAISE


def _cold_reraise_snap(
    *,
    hole: list[str],
    opener_bet: float = 6.0,
    three_bet: float = 18.0,
    four_bet: float | None = None,
    opener_stack: float = 150.0,
    three_stack: float = 150.0,
    four_stack: float = 150.0,
    pot: float | None = None,
):
    hero_to_call = four_bet if four_bet is not None else three_bet
    seats = {
        "1": SeatSnapshot(
            anchor="1", occupied=True, stack=99.0, street_bet=1.0, folded=True
        ),
        "2": SeatSnapshot(
            anchor="2", occupied=True, stack=98.0, street_bet=2.0, folded=True
        ),
        "3": SeatSnapshot(
            anchor="3",
            occupied=True,
            stack=opener_stack,
            street_bet=four_bet if four_bet is not None else opener_bet,
        ),
        "4": SeatSnapshot(
            anchor="4", occupied=True, stack=three_stack, street_bet=three_bet
        ),
        "5": SeatSnapshot(
            anchor="5", occupied=True, stack=150.0, street_bet=0.0, is_hero=True
        ),
    }
    if pot is None:
        pot = 1.0 + 2.0 + (four_bet if four_bet is not None else opener_bet) + three_bet
    return HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=pot,
        hero_to_act=True,
        to_call=hero_to_call,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=hole,
        hero_street_bet=0.0,
        seats=seats,
        occupied_seat_count=5,
    )


def test_cold_3bet_folds_suited_connector_and_aq():
    conn = decide_pairs_ak_strategy(_cold_reraise_snap(hole=["8h", "7h"]))
    assert conn.kind == ActionKind.FOLD
    assert "cold_3bet_fold" in conn.reason

    aq = decide_pairs_ak_strategy(_cold_reraise_snap(hole=["Ah", "Qd"]))
    assert aq.kind == ActionKind.FOLD
    assert "cold_3bet_fold" in aq.reason


def test_cold_3bet_calls_pair_only_with_implied_odds():
    good = decide_pairs_ak_strategy(_cold_reraise_snap(hole=["7h", "7d"]))
    assert good.kind == ActionKind.CALL
    assert "cold_3bet_call_pair_odds" in good.reason

    bad = decide_pairs_ak_strategy(
        _cold_reraise_snap(hole=["7h", "7d"], opener_stack=30.0, three_stack=30.0)
    )
    assert bad.kind == ActionKind.FOLD
    assert "cold_3bet_fold_pair_odds" in bad.reason


def test_cold_3bet_4bets_qq_and_ak():
    qq = decide_pairs_ak_strategy(_cold_reraise_snap(hole=["Qh", "Qs"]))
    assert qq.kind == ActionKind.RAISE
    assert qq.raise_pot_percent == 100
    assert "cold_3bet_4bet_QQ" in qq.reason

    ak = decide_pairs_ak_strategy(_cold_reraise_snap(hole=["Ah", "Kd"]))
    assert ak.kind == ActionKind.RAISE
    assert ak.raise_pot_percent == 75
    assert "cold_3bet_4bet_AKo" in ak.reason


def test_cold_4bet_pair_needs_implied_odds_and_aq_folds():
    good = decide_pairs_ak_strategy(
        _cold_reraise_snap(
            hole=["7h", "7d"],
            four_bet=40.0,
            opener_stack=200.0,
            three_stack=200.0,
        )
    )
    assert good.kind == ActionKind.CALL
    assert "cold_4bet_call_pair_odds" in good.reason

    bad = decide_pairs_ak_strategy(
        _cold_reraise_snap(
            hole=["7h", "7d"],
            four_bet=40.0,
            opener_stack=25.0,
            three_stack=25.0,
        )
    )
    assert bad.kind == ActionKind.FOLD
    assert "cold_4bet_fold_pair_odds" in bad.reason

    aq = decide_pairs_ak_strategy(
        _cold_reraise_snap(hole=["Ah", "Qd"], four_bet=40.0)
    )
    assert aq.kind == ActionKind.FOLD
    assert "cold_4bet_fold" in aq.reason


def test_aq_still_calls_3bet_after_our_open():
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=40.0,
        hero_to_act=True,
        to_call=14.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Ah", "Qd"],
        hero_street_bet=6.0,
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=200.0, street_bet=20.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=200.0, street_bet=6.0, is_hero=True
            ),
            "3": SeatSnapshot(
                anchor="3", occupied=True, stack=200.0, street_bet=2.0
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert "aqo_call_vs_3bet" in act.reason or act.reason.startswith("aqs_connector")


def _three_flush_snap(
    *,
    hole: list[str],
    board: list[str],
    pot: float,
    to_call: float,
    hero_bet: float = 0.0,
    villain_bet: float | None = None,
    extra_villain_bet: float | None = None,
):
    street = {3: "flop", 4: "turn", 5: "river"}[len(board)]
    vbet = villain_bet if villain_bet is not None else to_call + hero_bet
    seats = {
        "1": SeatSnapshot(
            anchor="1", occupied=True, stack=80.0, street_bet=vbet, is_hero=False
        ),
        "2": SeatSnapshot(
            anchor="2", occupied=True, stack=80.0, street_bet=hero_bet, is_hero=True
        ),
    }
    if extra_villain_bet is not None:
        seats["3"] = SeatSnapshot(
            anchor="3",
            occupied=True,
            stack=80.0,
            street_bet=extra_villain_bet,
            is_hero=False,
        )
    return HandSnapshot(
        street=street,
        board_card_count=len(board),
        pot=pot,
        hero_to_act=True,
        to_call=to_call,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=hole,
        board_cards=board,
        hero_street_bet=hero_bet,
        seats=seats,
    )


def test_set_three_flush_calls_half_to_75_and_folds_over_75():
    call = decide_pairs_ak_strategy(
        _three_flush_snap(
            hole=["7h", "7d"],
            board=["7c", "Ah", "2h", "Kh"],
            pot=40.0,
            to_call=20.0,
        )
    )
    assert call.kind == ActionKind.CALL
    assert call.reason == "set_straight_3flush_call_half_to_75pot"

    fold = decide_pairs_ak_strategy(
        _three_flush_snap(
            hole=["7h", "7d"],
            board=["7c", "Ah", "2h", "Kh"],
            pot=40.0,
            to_call=41.0,
        )
    )
    assert fold.kind == ActionKind.FOLD
    assert fold.reason == "set_straight_3flush_fold_over_75pot"


def test_straight_three_flush_raises_33_vs_small_bet():
    act = decide_pairs_ak_strategy(
        _three_flush_snap(
            hole=["7c", "6d"],
            board=["8h", "9h", "Th", "2s"],
            pot=40.0,
            to_call=12.0,
        )
    )
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 33
    assert act.reason == "set_straight_3flush_raise_33"


def test_set_three_flush_calls_raise_up_to_225x_and_folds_more():
    call = decide_pairs_ak_strategy(
        _three_flush_snap(
            hole=["Qh", "Qs"],
            board=["Qd", "Ah", "2h", "Kh"],
            pot=50.0,
            to_call=25.0,
            hero_bet=20.0,
            villain_bet=45.0,
        )
    )
    assert call.kind == ActionKind.CALL
    assert call.reason == "set_straight_3flush_call_raise_225x"

    fold = decide_pairs_ak_strategy(
        _three_flush_snap(
            hole=["Qh", "Qs"],
            board=["Qd", "Ah", "2h", "Kh"],
            pot=50.0,
            to_call=26.0,
            hero_bet=20.0,
            villain_bet=46.0,
        )
    )
    assert fold.kind == ActionKind.FOLD
    assert fold.reason == "set_straight_3flush_fold_raise_over_225x"


def test_straight_three_flush_folds_to_reraise():
    act = decide_pairs_ak_strategy(
        _three_flush_snap(
            hole=["7c", "6d"],
            board=["8h", "9h", "Th", "2s"],
            pot=80.0,
            to_call=30.0,
            hero_bet=20.0,
            villain_bet=35.0,
            extra_villain_bet=50.0,
        )
    )
    assert act.kind == ActionKind.FOLD
    assert act.reason == "set_straight_3flush_fold_reraise"


def test_river_two_card_straight_paired_calls_half_to_pot():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=40.0,
        hero_to_act=True,
        to_call=20.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["7c", "6d"],
        board_cards=["8s", "9h", "Td", "2c", "2s"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=80.0, street_bet=20.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=80.0, street_bet=0.0, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "straight_paired_river_call_half_to_pot"


def test_river_two_card_straight_paired_raises_small_bet_and_folds_over_pot():
    small = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=40.0,
        hero_to_act=True,
        to_call=12.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["7c", "6d"],
        board_cards=["8s", "9h", "Td", "2c", "2s"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=80.0, street_bet=12.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=80.0, street_bet=0.0, is_hero=True
            ),
        },
    )
    raise_act = decide_pairs_ak_strategy(small)
    assert raise_act.kind == ActionKind.RAISE
    assert raise_act.raise_pot_percent == 33
    assert raise_act.reason == "straight_paired_river_raise_33"

    over = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=40.0,
        hero_to_act=True,
        to_call=41.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["7c", "6d"],
        board_cards=["8s", "9h", "Td", "2c", "2s"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=80.0, street_bet=41.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=80.0, street_bet=0.0, is_hero=True
            ),
        },
    )
    fold = decide_pairs_ak_strategy(over)
    assert fold.kind == ActionKind.FOLD
    assert fold.reason == "straight_paired_river_fold_over_pot"


def test_river_two_card_straight_paired_calls_raise_under_3pot():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=60.0,
        hero_to_act=True,
        to_call=40.0,
        hero_street_bet=20.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["7c", "6d"],
        board_cards=["8s", "9h", "Td", "2c", "2s"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=80.0, street_bet=60.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=80.0, street_bet=20.0, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "straight_paired_river_call_raise_lt_3pot"


def test_river_two_card_straight_paired_folds_raise_over_3pot():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=60.0,
        hero_to_act=True,
        to_call=181.0,
        hero_street_bet=20.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["7c", "6d"],
        board_cards=["8s", "9h", "Td", "2c", "2s"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=200.0, street_bet=201.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=200.0, street_bet=20.0, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "straight_paired_river_fold_raise_over_3pot"


def test_two_card_vs_one_card_straight_examples():
    assert hero_two_card_straight(
        hole_cards=["8c", "9d"], board_cards=["6s", "7h", "Td", "2c", "3s"]
    )
    assert not hero_two_card_straight(
        hole_cards=["8c", "9d"], board_cards=["6s", "7h", "9h", "Td", "2c"]
    )


def test_one_card_straight_three_flush_does_not_use_two_card_line():
    act = decide_pairs_ak_strategy(
        _three_flush_snap(
            hole=["8c", "9d"],
            board=["6h", "7h", "9h", "Td", "2c"],
            pot=40.0,
            to_call=12.0,
        )
    )
    assert "set_straight_3flush" not in act.reason


def test_river_one_card_straight_paired_does_not_use_two_card_line():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=40.0,
        hero_to_act=True,
        to_call=12.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["8c", "9d"],
        board_cards=["6s", "7h", "9c", "Td", "6d"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=80.0, street_bet=12.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=80.0, street_bet=0.0, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert "straight_paired_river" not in act.reason


def _turn_mw_fd_snap(*, hole: list[str], stack: float, to_call: float = 10.0, pot: float = 30.0):
    return HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=pot,
        hero_to_act=True,
        to_call=to_call,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=hole,
        board_cards=["2h", "9h", "Kc", "3d"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=stack, street_bet=to_call, is_hero=False
            ),
            "3": SeatSnapshot(
                anchor="3", occupied=True, stack=stack, street_bet=to_call, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=stack, street_bet=0.0, is_hero=True
            ),
        },
    )


def test_turn_multiway_j_high_flush_draw_folds_to_bet_and_call():
    snap = _turn_mw_fd_snap(hole=["Jh", "8h"], stack=200.0)
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "turn_mw_fd_fold_below_q"


def test_turn_multiway_q_high_flush_draw_calls_with_implied_odds():
    snap = _turn_mw_fd_snap(hole=["Qh", "8h"], stack=200.0)
    assert speculative_spec_draw_call_ok(snap)
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "turn_mw_fd_call_qplus_odds"


def test_turn_multiway_q_high_flush_draw_folds_bad_odds():
    snap = _turn_mw_fd_snap(hole=["Qh", "8h"], stack=8.0, to_call=20.0, pot=30.0)
    assert not speculative_spec_draw_call_ok(snap)
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "turn_mw_fd_fold_qplus_odds"


def _one_card_straight_snap(
    *,
    hole: list[str],
    board: list[str],
    pot: float,
    to_call: float = 0.0,
    hero_bet: float = 0.0,
    villain_bet: float | None = None,
    can_check: bool = False,
):
    street = {4: "turn", 5: "river"}[len(board)]
    vbet = villain_bet if villain_bet is not None else to_call + hero_bet
    labels = ["FOLD", "CHECK"] if can_check and to_call <= 0.05 else ["FOLD", "CALL", "RAISE"]
    if can_check and to_call <= 0.05:
        labels = ["FOLD", "CHECK", "BET"]
    return HandSnapshot(
        street=street,
        board_card_count=len(board),
        pot=pot,
        hero_to_act=True,
        to_call=to_call,
        action_labels=labels,
        check_call_mode="check" if to_call <= 0.05 else "call",
        hero_hole_cards=hole,
        board_cards=board,
        hero_street_bet=hero_bet,
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=80.0, street_bet=vbet, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=80.0, street_bet=hero_bet, is_hero=True
            ),
        },
    )


def test_one_card_straight_classification_examples():
    assert hero_one_card_straight(
        hole_cards=["8c", "9d"], board_cards=["6s", "7h", "9h", "Td", "2c"]
    )
    assert hero_bottom_end_one_card_straight(
        hole_cards=["9c", "2d"], board_cards=["Ts", "Jh", "Qd", "Kc"]
    )
    assert hero_nut_straight(
        hole_cards=["Jc", "2d"], board_cards=["Ts", "Qh", "Kd", "Ac"]
    )
    assert not hero_nut_straight(
        hole_cards=["8c", "2d"], board_cards=["6s", "7h", "9c", "Td"]
    )


def test_bottom_end_one_card_straight_folds_to_bet():
    snap = _one_card_straight_snap(
        hole=["9c", "2d"],
        board=["Ts", "Jh", "Qd", "Kc"],
        pot=40.0,
        to_call=20.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "one_card_straight_bottom_fold"


def test_turn_non_nut_one_card_straight_check_calls_pot():
    checked = decide_pairs_ak_strategy(
        _one_card_straight_snap(
            hole=["8c", "2d"],
            board=["6s", "7h", "9c", "Td"],
            pot=40.0,
            can_check=True,
        )
    )
    assert checked.kind == ActionKind.CHECK
    assert checked.reason == "one_card_straight_turn_check"

    still_check_snap = _one_card_straight_snap(
        hole=["8c", "2d"],
        board=["6s", "7h", "9c", "Td"],
        pot=40.0,
        can_check=True,
    )
    still_check_snap.premium_top_set_flop_line = "check_check"
    still_check = decide_pairs_ak_strategy(still_check_snap)
    assert still_check.kind == ActionKind.CHECK
    assert still_check.reason == "one_card_straight_turn_check"

    call = decide_pairs_ak_strategy(
        _one_card_straight_snap(
            hole=["8c", "2d"],
            board=["6s", "7h", "9c", "Td"],
            pot=40.0,
            to_call=40.0,
        )
    )
    assert call.kind == ActionKind.CALL
    assert call.reason == "one_card_straight_turn_call_pot"

    fold = decide_pairs_ak_strategy(
        _one_card_straight_snap(
            hole=["8c", "2d"],
            board=["6s", "7h", "9c", "Td"],
            pot=40.0,
            to_call=41.0,
        )
    )
    assert fold.kind == ActionKind.FOLD
    assert fold.reason == "one_card_straight_turn_fold_over_pot"


def test_turn_nut_one_card_straight_skips_vulnerable_line():
    act = decide_pairs_ak_strategy(
        _one_card_straight_snap(
            hole=["Jc", "2d"],
            board=["Ts", "Qh", "Kd", "Ac"],
            pot=40.0,
            to_call=20.0,
        )
    )
    assert "one_card_straight_turn" not in act.reason


def test_river_one_card_straight_bets_half_and_calls_3x_raise():
    bet = decide_pairs_ak_strategy(
        _one_card_straight_snap(
            hole=["8c", "2d"],
            board=["6s", "7h", "9c", "Td", "2h"],
            pot=40.0,
            can_check=True,
        )
    )
    assert bet.kind == ActionKind.BET_POT_PERCENT
    assert bet.raise_pot_percent == 50
    assert bet.reason == "one_card_straight_river_bet_half"

    call = decide_pairs_ak_strategy(
        _one_card_straight_snap(
            hole=["8c", "2d"],
            board=["6s", "7h", "9c", "Td", "2h"],
            pot=60.0,
            to_call=40.0,
            hero_bet=20.0,
            villain_bet=60.0,
        )
    )
    assert call.kind == ActionKind.CALL
    assert call.reason == "one_card_straight_river_call_raise_3x"

    fold = decide_pairs_ak_strategy(
        _one_card_straight_snap(
            hole=["8c", "2d"],
            board=["6s", "7h", "9c", "Td", "2h"],
            pot=80.0,
            to_call=41.0,
            hero_bet=20.0,
            villain_bet=61.0,
        )
    )
    assert fold.kind == ActionKind.FOLD
    assert fold.reason == "one_card_straight_river_fold_raise_over_3x"


def test_river_one_card_straight_facing_bet_sizes():
    small = decide_pairs_ak_strategy(
        _one_card_straight_snap(
            hole=["8c", "2d"],
            board=["6s", "7h", "9c", "Td", "2h"],
            pot=40.0,
            to_call=12.0,
        )
    )
    assert small.kind == ActionKind.RAISE
    assert small.raise_pot_percent == 33
    assert small.reason == "one_card_straight_river_raise_33"

    mid = decide_pairs_ak_strategy(
        _one_card_straight_snap(
            hole=["8c", "2d"],
            board=["6s", "7h", "9c", "Td", "2h"],
            pot=40.0,
            to_call=20.0,
        )
    )
    assert mid.kind == ActionKind.CALL
    assert mid.reason == "one_card_straight_river_call_half_to_pot"

    over = decide_pairs_ak_strategy(
        _one_card_straight_snap(
            hole=["8c", "2d"],
            board=["6s", "7h", "9c", "Td", "2h"],
            pot=40.0,
            to_call=41.0,
        )
    )
    assert over.kind == ActionKind.FOLD
    assert over.reason == "one_card_straight_river_fold_over_pot"


def test_river_one_card_straight_flush_board_calls_two_thirds_no_raise():
    small = decide_pairs_ak_strategy(
        _one_card_straight_snap(
            hole=["8c", "2d"],
            board=["6h", "7h", "9c", "Td", "2h"],
            pot=30.0,
            to_call=10.0,
        )
    )
    assert small.kind == ActionKind.CALL
    assert small.reason == "one_card_straight_river_call_flush_two_thirds"

    two_thirds = decide_pairs_ak_strategy(
        _one_card_straight_snap(
            hole=["8c", "2d"],
            board=["6h", "7h", "9c", "Td", "2h"],
            pot=30.0,
            to_call=20.0,
        )
    )
    assert two_thirds.kind == ActionKind.CALL
    assert two_thirds.reason == "one_card_straight_river_call_flush_two_thirds"

    over = decide_pairs_ak_strategy(
        _one_card_straight_snap(
            hole=["8c", "2d"],
            board=["6h", "7h", "9c", "Td", "2h"],
            pot=30.0,
            to_call=21.0,
        )
    )
    assert over.kind == ActionKind.FOLD
    assert over.reason == "one_card_straight_river_fold_flush_over_two_thirds"


def test_river_one_card_straight_folds_any_3bet():
    snap = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=80.0,
        hero_to_act=True,
        to_call=30.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["8c", "2d"],
        board_cards=["6s", "7h", "9c", "Td", "2h"],
        hero_street_bet=28.0,
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=80.0, street_bet=12.0, is_hero=False
            ),
            "3": SeatSnapshot(
                anchor="3", occupied=True, stack=80.0, street_bet=58.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=80.0, street_bet=28.0, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "one_card_straight_river_fold_3bet"


def _river_called_then_raised_snap(*, hole: list[str], board: list[str]):
    return HandSnapshot(
        street="river",
        board_card_count=5,
        pot=70.0,
        hero_to_act=True,
        to_call=30.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=hole,
        board_cards=board,
        hero_street_bet=20.0,
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=80.0, street_bet=20.0, is_hero=False
            ),
            "3": SeatSnapshot(
                anchor="3", occupied=True, stack=80.0, street_bet=50.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=80.0, street_bet=20.0, is_hero=True
            ),
        },
    )


def test_river_one_card_straight_folds_raise_after_call_without_nuts():
    act = decide_pairs_ak_strategy(
        _river_called_then_raised_snap(
            hole=["8c", "2d"],
            board=["6s", "7h", "9c", "Td", "3h"],
        )
    )
    assert act.kind == ActionKind.FOLD
    assert act.reason == "one_card_straight_river_fold_raise_after_call"


def test_river_one_card_straight_calls_raise_after_call_with_nuts():
    act = decide_pairs_ak_strategy(
        _river_called_then_raised_snap(
            hole=["Jc", "3d"],
            board=["Ts", "Qh", "Kd", "Ac", "2s"],
        )
    )
    assert hero_nut_straight(
        hole_cards=["Jc", "3d"], board_cards=["Ts", "Qh", "Kd", "Ac", "2s"]
    )
    assert act.kind == ActionKind.CALL
    assert act.reason == "one_card_straight_river_call_raise_after_call_nuts"


def test_river_one_card_straight_folds_raise_after_call_when_flush_on_board():
    act = decide_pairs_ak_strategy(
        _river_called_then_raised_snap(
            hole=["Jc", "3d"],
            board=["Th", "Qh", "Kh", "Ac", "2s"],
        )
    )
    assert act.kind == ActionKind.FOLD
    assert act.reason == "one_card_straight_river_fold_raise_after_call_flush"


def test_draw_does_not_delay_lead_after_flop_checks_through():
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=2.5,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        premium_top_set_flop_line="check_check",
        hero_bb_limped_pot=False,
        hero_saw_flop=True,
        hero_defended_as_bb=True,
        hero_hole_cards=["Jh", "Qc"],
        board_cards=["Ac", "8s", "9h", "7s"],
        seats={
            "3": SeatSnapshot(anchor="3", occupied=True, stack=47.0, is_hero=False),
            "6": SeatSnapshot(anchor="6", occupied=True, stack=79.0, is_hero=True),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CHECK
    assert act.reason == "spec_draw_check"
