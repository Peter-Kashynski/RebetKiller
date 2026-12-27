from src.decision.action import ActionKind
from src.decision.pairs_ak_strategy import decide_pairs_ak_strategy
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot
from src.state.tracker import HandTracker


def _river_facing(
    *,
    hole: list[str],
    board: list[str],
    pot: float,
    to_call: float,
    hero_checked: bool = True,
    labels: list[str] | None = None,
) -> HandSnapshot:
    return HandSnapshot(
        street="river",
        board_card_count=5,
        pot=pot,
        hero_to_act=True,
        to_call=to_call,
        action_labels=labels or ["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_checked=hero_checked,
        hero_checked_this_street=hero_checked,
        hero_hole_cards=hole,
        board_cards=board,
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


def test_two_pair_river_check_still_calls_75_pot():
    snap = _river_facing(
        hole=["Jd", "Kc"],
        board=["Qc", "3h", "Kh", "Jh", "8s"],
        pot=40.0,
        to_call=30.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL


def test_two_pair_river_check_folds_over_75_pot():
    snap = _river_facing(
        hole=["Jd", "Kc"],
        board=["Qc", "3h", "Kh", "Jh", "8s"],
        pot=40.0,
        to_call=35.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD


def test_straight_flush_check_call_not_capped_over_75_pot():
    snap = _river_facing(
        hole=["Kh", "Qh"],
        board=["Jh", "Th", "9h", "2c", "3d"],
        pot=50.0,
        to_call=45.0,
        labels=["FOLD", "CALL"],
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason != "river_check_fold_over_75"


def test_top_boat_river_check_still_calls_pot():
    snap = _river_facing(
        hole=["Ah", "Kd"],
        board=["3d", "3h", "3s", "Ac", "9d"],
        pot=40.0,
        to_call=40.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason != "river_check_fold_over_75"


def test_flush_river_check_still_raises_vs_bet():
    snap = _river_facing(
        hole=["Ah", "Kh"],
        board=["2h", "7h", "9h", "3c", "4d"],
        pot=40.0,
        to_call=20.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.RAISE


def test_flush_river_jam_call_not_capped_when_no_raise():
    snap = _river_facing(
        hole=["Ah", "Kh"],
        board=["2h", "7h", "9h", "3c", "4d"],
        pot=40.0,
        to_call=80.0,
        labels=["FOLD", "CALL"],
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.CALL
    assert act.reason != "river_check_fold_over_75"


def test_one_pair_river_check_folds_over_75_pot():
    snap = _river_facing(
        hole=["8h", "8c"],
        board=["7d", "5s", "2c", "Kh", "3d"],
        pot=40.0,
        to_call=35.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind == ActionKind.FOLD


def test_board_quads_chop_still_never_folds_after_check():
    snap = _river_facing(
        hole=["8c", "9c"],
        board=["3d", "3h", "3s", "3c", "Ah"],
        pot=40.0,
        to_call=80.0,
    )
    act = decide_pairs_ak_strategy(snap)
    assert act.kind != ActionKind.FOLD


def _stabilize(tracker: HandTracker, snap: HandSnapshot) -> HandSnapshot:
    tracker.update(snap)
    stable, _events = tracker.update(snap)
    return stable


def test_tracker_keeps_river_check_after_badge_clears():
    tracker = HandTracker()
    river = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=8.14,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_checked=False,
        board_cards=["Qc", "3h", "Kh", "Jh", "8s"],
        hero_hole_cards=["Jd", "Kc"],
        seats={
            "2": SeatSnapshot(anchor="2", occupied=True, stack=46.47, is_hero=True)
        },
        occupied_seat_count=2,
    )
    _stabilize(tracker, river)
    checked = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=8.14,
        hero_to_act=False,
        action_labels=["FOLD", "CHECK"],
        check_call_mode="check",
        hero_checked=True,
        board_cards=["Qc", "3h", "Kh", "Jh", "8s"],
        hero_hole_cards=["Jd", "Kc"],
        seats={
            "2": SeatSnapshot(anchor="2", occupied=True, stack=46.47, is_hero=True)
        },
        occupied_seat_count=2,
    )
    _stabilize(tracker, checked)
    facing = HandSnapshot(
        street="river",
        board_card_count=5,
        pot=79.9,
        hero_to_act=True,
        to_call=71.76,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_checked=False,
        board_cards=["Qc", "3h", "Kh", "Jh", "8s"],
        hero_hole_cards=["Jd", "Kc"],
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                stack=0.0,
                street_bet=71.76,
                is_hero=False,
            ),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=46.47, is_hero=True),
        },
        occupied_seat_count=2,
    )
    stable = _stabilize(tracker, facing)
    assert stable.hero_checked_this_street
    act = decide_pairs_ak_strategy(stable)
    assert act.kind == ActionKind.FOLD
