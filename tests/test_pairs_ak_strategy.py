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
    assert lead.raise_pot_percent == 75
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
    assert limped.raise_pot_percent == 75
    assert "set_flop_limped_bet" in limped.reason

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
                anchor="1", occupied=True, stack=10.0, street_bet=5.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=90.0, street_bet=0.0, is_hero=True
            ),
        },
    )
    # pool=10+5+10=25; min≈5/0.35*1.5≈21.4 → call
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
    # pool=19 < ~21.4 → fold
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
    assert decide_pairs_ak_strategy(big_xr).kind == ActionKind.FOLD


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
        seats={"2": SeatSnapshot(anchor="2", occupied=True, stack=90.0, is_hero=True)},
    )
    assert decide_pairs_ak_strategy(snap).kind == ActionKind.FOLD