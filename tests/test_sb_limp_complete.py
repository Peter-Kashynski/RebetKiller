from src.decision.action import ActionKind
from src.decision.pairs_ak_strategy import decide_pairs_ak_strategy
from src.poker.position_8max import TableLayout8
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def _sb_limp_to_act(*, hole: list[str], to_call: float = 1.0, villain_bet: float = 2.0):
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
            "1": SeatSnapshot(anchor="1", occupied=True, stack=380.0, street_bet=2.0),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=390.0, folded=True),
            "3": SeatSnapshot(
                anchor="3", occupied=True, stack=420.0, street_bet=1.0, is_hero=True
            ),
            "4": SeatSnapshot(
                anchor="4", occupied=True, stack=400.0, street_bet=villain_bet
            ),
        },
    )


def test_sb_limp_half_bb_calls_broadway_out_of_range(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )
    snap = _sb_limp_to_act(hole=["Qh", "Td"])
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "sb_limp_complete_call_QTo"


def test_sb_limp_half_bb_calls_54s(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )
    snap = _sb_limp_to_act(hole=["5h", "4h"])
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert "sb_limp_complete_call" in act.reason


def test_sb_limp_half_bb_calls_offsuit_connector(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )
    snap = _sb_limp_to_act(hole=["7h", "6d"])
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "sb_limp_complete_call_76o"


def test_sb_limp_half_bb_folds_43o(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )
    snap = _sb_limp_to_act(hole=["4h", "3d"])
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "pairs_ak_fold_out_of_range"


def test_sb_limp_half_bb_folds_trash(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )
    snap = _sb_limp_to_act(hole=["7h", "2d"])
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "pairs_ak_fold_out_of_range"


def test_sb_limp_67o_completes_when_limpers_match_bb():
    """Live miss: two seats at the BB hid the button, so SB 67o folded."""
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=1.25,
        hero_to_act=True,
        to_call=0.25,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=["6h", "7s"],
        hero_street_bet=0.25,
        occupied_seat_count=4,
        hero_defended_as_bb=True,
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=21.11, folded=True),
            "2": SeatSnapshot(
                anchor="2",
                occupied=True,
                stack=99.75,
                street_bet=0.25,
                is_hero=True,
                hole_cards=["6h", "7s"],
            ),
            "5": SeatSnapshot(anchor="5", occupied=True, stack=3.3, street_bet=0.5),
            "8": SeatSnapshot(anchor="8", occupied=True, stack=5.0, street_bet=0.5),
        },
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason == "sb_limp_complete_call_76o"


def test_sb_facing_bb_raise_reverts_to_old_range(monkeypatch):
    monkeypatch.setattr(
        "src.decision.pairs_ak_strategy._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=2),
    )
    snap = _sb_limp_to_act(hole=["Qh", "Td"], to_call=4.0, villain_bet=6.0)
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD
    assert act.reason == "pairs_ak_fold_out_of_range"