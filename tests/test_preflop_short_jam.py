from src.decision.action import ActionKind
from src.decision.pairs_ak_strategy import (
    _facing_cheap_preflop_short_jam,
    decide_pairs_ak_strategy,
)
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def _jam_snap(
    *,
    hero_hole: list[str],
    hero_bet: float,
    to_call: float,
    jam_bet: float,
    extra_villain=None,
) -> HandSnapshot:
    seats = {
        "1": SeatSnapshot(
            anchor="1",
            occupied=True,
            stack=0.0,
            street_bet=jam_bet,
            is_hero=False,
        ),
        "2": SeatSnapshot(
            anchor="2",
            occupied=True,
            stack=90.0,
            street_bet=hero_bet,
            is_hero=True,
        ),
    }
    if extra_villain is not None:
        seats.update(extra_villain)
    return HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=hero_bet + jam_bet + to_call,
        hero_to_act=True,
        to_call=to_call,
        hero_street_bet=hero_bet,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=hero_hole,
        preflop_raiser_anchor="1",
        seats=seats,
    )


def test_cheap_jam_detection():
    snap = _jam_snap(hero_hole=["5h", "5d"], hero_bet=10.0, to_call=35.0, jam_bet=45.0)
    assert _facing_cheap_preflop_short_jam(snap)


def test_expensive_jam_not_cheap():
    snap = _jam_snap(hero_hole=["5h", "5d"], hero_bet=10.0, to_call=50.0, jam_bet=60.0)
    assert not _facing_cheap_preflop_short_jam(snap)


def test_live_reraise_over_jam_blocks_short_line():
    snap = _jam_snap(
        hero_hole=["5h", "5d"],
        hero_bet=10.0,
        to_call=25.0,
        jam_bet=30.0,
        extra_villain={
            "3": SeatSnapshot(
                anchor="3",
                occupied=True,
                stack=60.0,
                street_bet=55.0,
                is_hero=False,
            ),
        },
    )
    assert not _facing_cheap_preflop_short_jam(snap)


def test_small_pair_calls_cheap_jam_despite_bad_implied():
    snap = _jam_snap(hero_hole=["5h", "5d"], hero_bet=12.0, to_call=36.0, jam_bet=48.0)
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "preflop_short_jam_call"


def test_connector_folds_cheap_jam():
    snap = _jam_snap(hero_hole=["5h", "4h"], hero_bet=12.0, to_call=36.0, jam_bet=48.0)
    act = decide_pairs_ak_strategy(snap)
    assert act.reason == "preflop_short_jam_fold"


def test_suited_ace_calls_cheap_jam():
    snap = _jam_snap(hero_hole=["Ah", "5h"], hero_bet=12.0, to_call=36.0, jam_bet=48.0)
    assert decide_pairs_ak_strategy(snap).reason == "preflop_short_jam_call"


def test_out_of_range_still_folds_bad_jam():
    snap = _jam_snap(hero_hole=["9h", "2c"], hero_bet=12.0, to_call=36.0, jam_bet=48.0)
    assert decide_pairs_ak_strategy(snap).reason == "preflop_short_jam_fold"


def test_micro_reopen_shove_not_short_jam_call():
    snap = _jam_snap(
        hero_hole=["Ah", "Kh"],
        hero_bet=3.0,
        to_call=1.0,
        jam_bet=4.0,
    )
    assert not _facing_cheap_preflop_short_jam(snap)
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert "pairs_ak_raise_vs_reopen_preflop" in act.reason


def test_aks_raises_100_pct_vs_jam_and_cold_call():
    snap = _jam_snap(
        hero_hole=["As", "Ks"],
        hero_bet=3.0,
        to_call=1.0,
        jam_bet=4.0,
        extra_villain={
            "3": SeatSnapshot(
                anchor="3",
                occupied=True,
                stack=80.0,
                street_bet=4.0,
                is_hero=False,
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 100
    assert "pairs_ak_raise_vs_reopen_preflop" in act.reason


def test_ak_still_3bets_open_before_jam_rule():
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=15.0,
        hero_to_act=True,
        to_call=9.0,
        hero_street_bet=2.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Ah", "Kh"],
        preflop_raiser_anchor="1",
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=80.0, street_bet=12.0, is_hero=False
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=88.0, street_bet=2.0, is_hero=True
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE
    assert "pairs_ak_3bet" in act.reason