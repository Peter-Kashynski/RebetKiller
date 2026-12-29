from src.decision.action import ActionKind
from src.decision.pairs_ak_strategy import decide_pairs_ak_strategy
from src.poker.position_8max import (
    TableLayout8,
    hero_is_big_blind_preflop,
    infer_bb_size,
    voluntary_raise_present,
)
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot
from src.strategy.pairs_ak_ranges import bb_min_open_call_shape


def _bb_vs_open(
    *,
    hole: list[str],
    open_to: float = 1.0,
    to_call: float = 0.5,
    extra_caller: bool = False,
):
    seats = {
        "3": SeatSnapshot(
            anchor="3", occupied=True, stack=24.0, street_bet=0.25, folded=False
        ),
        "4": SeatSnapshot(
            anchor="4", occupied=True, stack=22.0, street_bet=0.5, is_hero=True
        ),
        "5": SeatSnapshot(
            anchor="5", occupied=True, stack=26.0, street_bet=open_to
        ),
    }
    if extra_caller:
        seats["6"] = SeatSnapshot(
            anchor="6", occupied=True, stack=25.0, street_bet=open_to
        )
    return HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=0.75 + open_to + (open_to if extra_caller else 0.0),
        hero_to_act=True,
        to_call=to_call,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=hole,
        hero_street_bet=0.5,
        occupied_seat_count=len(seats),
        seats=seats,
    )


def _sb_vs_min_open(*, hole: list[str]):
    return HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=1.75,
        hero_to_act=True,
        to_call=0.75,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=hole,
        hero_street_bet=0.25,
        occupied_seat_count=3,
        seats={
            "3": SeatSnapshot(
                anchor="3", occupied=True, stack=22.0, street_bet=0.25, is_hero=True
            ),
            "4": SeatSnapshot(anchor="4", occupied=True, stack=22.0, street_bet=0.5),
            "5": SeatSnapshot(anchor="5", occupied=True, stack=26.0, street_bet=1.0),
        },
    )


def test_sb_range_includes_broadway_connectors_and_one_gappers():
    assert bb_min_open_call_shape("QTo")
    assert bb_min_open_call_shape("54s")
    assert bb_min_open_call_shape("86s")
    assert bb_min_open_call_shape("KJo")
    assert not bb_min_open_call_shape("72o")
    assert not bb_min_open_call_shape("Q5o")
    assert not bb_min_open_call_shape("76o")


def test_bb_min_open_calls_broadway(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )
    snap = _bb_vs_open(hole=["Qh", "Td"])
    assert hero_is_big_blind_preflop(snap, TableLayout8(button_anchor=2))
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "bb_min_open_call_QTo"


def test_bb_min_open_calls_suited_connector_and_one_gapper(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )
    for hole, key in ((["5h", "4h"], "54s"), (["8h", "6h"], "86s")):
        act = decide_pairs_ak_strategy(_bb_vs_open(hole=hole, extra_caller=True))
        assert act.kind == ActionKind.CALL
        assert act.reason == f"bb_min_open_call_{key}"


def test_bb_min_open_folds_trash(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )
    act = decide_pairs_ak_strategy(_bb_vs_open(hole=["7h", "2d"]))
    assert act.kind == ActionKind.FOLD
    assert act.reason == "pairs_ak_fold_out_of_range"


def test_bb_min_open_still_folds_offsuit_connector(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )
    act = decide_pairs_ak_strategy(_bb_vs_open(hole=["7h", "6d"]))
    assert act.kind == ActionKind.FOLD
    assert act.reason == "pairs_ak_fold_out_of_range"


def test_bb_larger_open_keeps_old_range(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )
    snap = _bb_vs_open(hole=["Qh", "Td"], open_to=1.5, to_call=1.0)
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "pairs_ak_fold_out_of_range"


def test_sb_facing_min_open_does_not_use_bb_range(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )
    act = decide_pairs_ak_strategy(_sb_vs_min_open(hole=["Qh", "Td"]))
    assert act.kind == ActionKind.FOLD
    assert act.reason == "pairs_ak_fold_out_of_range"


def test_bb_min_open_uses_tracker_bb_flag_when_hu():
    snap = _bb_vs_open(hole=["Qh", "Td"])
    snap.hero_defended_as_bb = True
    snap.seats["3"].folded = True
    snap.seats["3"].street_bet = None
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "bb_min_open_call_QTo"


def test_bb_ako_still_3bets_vs_min_open(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )
    act = decide_pairs_ak_strategy(_bb_vs_open(hole=["As", "Kc"]))
    assert act.kind == ActionKind.RAISE
    assert "pairs_ak_3bet_vs_open_AKo" in act.reason


def test_bb_min_open_detects_bb_from_posts_without_layout():
    snap = _bb_vs_open(hole=["8h", "6h"], extra_caller=True)
    assert hero_is_big_blind_preflop(snap, None)
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "bb_min_open_call_86s"


def test_bb_min_open_sb_folded_callers_still_call_one_gapper(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )

    snap = _bb_vs_open(hole=["8h", "6h"], extra_caller=True)
    snap.seats["3"].folded = True
    snap.seats["3"].street_bet = None
    assert hero_is_big_blind_preflop(snap, None)
    from src.decision.pairs_ak_strategy import _preflop_bb_size

    assert _preflop_bb_size(snap) == 0.5
    assert voluntary_raise_present(snap, bb_size=_preflop_bb_size(snap))
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "bb_min_open_call_86s"


def test_bb_min_open_sb_folded_ak_3bets_and_aq_calls(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )

    ak = _bb_vs_open(hole=["As", "Kc"], extra_caller=True)
    ak.seats["3"].folded = True
    ak.seats["3"].street_bet = None
    ak_act = decide_pairs_ak_strategy(ak)
    assert ak_act.kind == ActionKind.RAISE
    assert "pairs_ak_3bet_vs_open_AKo" in ak_act.reason

    aq = _bb_vs_open(hole=["Ah", "Qd"], extra_caller=True)
    aq.seats["3"].folded = True
    aq.seats["3"].street_bet = None
    aq_act = decide_pairs_ak_strategy(aq)
    assert aq_act.kind == ActionKind.CALL
    assert "aqo_call_vs_open" in aq_act.reason
