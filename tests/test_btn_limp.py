from src.decision.action import ActionKind
from src.decision.pairs_ak_strategy import decide_pairs_ak_strategy
from src.poker.position_8max import TableLayout8
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def _btn_to_act(*, hole: list[str], to_call: float = 2.0, villain_bet: float = 2.0):
    return HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=5.0,
        hero_to_act=True,
        to_call=to_call,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=hole,
        occupied_seat_count=4,
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=380.0, street_bet=1.0),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=400.0, street_bet=0.0, is_hero=True
            ),
            "3": SeatSnapshot(anchor="3", occupied=True, stack=390.0, street_bet=2.0),
            "4": SeatSnapshot(
                anchor="4", occupied=True, stack=420.0, street_bet=villain_bet
            ),
        },
    )


def test_btn_limps_broadway_same_as_sb(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )
    snap = _btn_to_act(hole=["Qh", "Td"])
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "btn_limp_call_QTo"


def test_btn_limps_suited_one_gapper_same_as_sb(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )
    snap = _btn_to_act(hole=["6h", "4h"])
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "btn_limp_call_64s"


def test_btn_limps_offsuit_connector_same_as_sb(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )
    snap = _btn_to_act(hole=["7h", "6d"])
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "btn_limp_call_76o"


def test_btn_folds_trash(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )
    snap = _btn_to_act(hole=["7h", "2d"])
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "pairs_ak_fold_out_of_range"


def test_btn_facing_raise_does_not_use_limp_range(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )
    snap = _btn_to_act(hole=["Qh", "Td"], to_call=6.0, villain_bet=6.0)
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "pairs_ak_fold_out_of_range"


def test_btn_limps_67o_when_limpers_match_bb():
    """Live miss: several limps at the BB hid the button, so BTN 67o folded."""
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=2.25,
        hero_to_act=True,
        to_call=0.5,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["6c", "7d"],
        occupied_seat_count=7,
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=26.07, street_bet=0.25),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=19.43, street_bet=0.5),
            "4": SeatSnapshot(anchor="4", occupied=True, stack=33.45, folded=True),
            "5": SeatSnapshot(anchor="5", occupied=True, stack=29.69, street_bet=0.5),
            "6": SeatSnapshot(anchor="6", occupied=True, stack=6.0, street_bet=0.5),
            "7": SeatSnapshot(anchor="7", occupied=True, stack=14.01, street_bet=0.5),
            "8": SeatSnapshot(
                anchor="8",
                occupied=True,
                stack=37.19,
                is_hero=True,
                hole_cards=["6c", "7d"],
            ),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "btn_limp_call_76o"


def test_btn_first_in_still_folds_broadway(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=True,
        to_call=2.0,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["Qh", "Td"],
        occupied_seat_count=3,
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=380.0, street_bet=1.0),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=400.0, street_bet=0.0, is_hero=True
            ),
            "3": SeatSnapshot(anchor="3", occupied=True, stack=390.0, street_bet=2.0),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "pairs_ak_fold_out_of_range"
