from src.decision.action import ActionKind
from src.decision.pairs_ak_strategy import decide_pairs_ak_strategy
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def _seats(*, n: int, hero_bet: float | None = None, villain_bet: float | None = None):
    seats = {
        "1": SeatSnapshot(
            anchor="1",
            occupied=True,
            stack=90.0,
            street_bet=hero_bet,
            is_hero=True,
            name="Hero",
        )
    }
    for i in range(2, n + 1):
        seats[str(i)] = SeatSnapshot(
            anchor=str(i),
            occupied=True,
            stack=90.0,
            street_bet=villain_bet if i == 2 else None,
            is_hero=False,
            name=f"V{i}",
        )
    return seats


def _snap(
    *,
    street: str,
    hole: list[str],
    board: list[str],
    pot: float,
    players: int = 2,
    to_call: float | None = None,
    hero_bet: float | None = None,
    villain_bet: float | None = None,
    raised: bool = False,
    can_check: bool = True,
) -> HandSnapshot:
    facing = to_call is not None and to_call > 0.05
    labels = ["FOLD", "CALL", "RAISE"] if facing else (
        ["FOLD", "CHECK", "BET"] if can_check else ["FOLD", "CALL", "RAISE"]
    )
    return HandSnapshot(
        street=street,
        board_card_count=len(board),
        pot=pot,
        hero_to_act=True,
        to_call=to_call,
        opponent_bet=to_call,
        action_labels=labels,
        check_call_mode="call" if facing else "check",
        hero_hole_cards=hole,
        board_cards=board,
        hero_street_bet=hero_bet,
        preflop_raiser_anchor="2" if raised else None,
        seats=_seats(n=players, hero_bet=hero_bet, villain_bet=villain_bet),
        occupied_seat_count=players,
    )


def test_limped_flop_jt_bets_half_when_checked_to():
    act = decide_pairs_ak_strategy(
        _snap(street="flop", hole=["Jh", "Td"], board=["2c", "4d", "Th"], pot=6.0)
    )
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 50
    assert act.reason == "limped_top_pair_flop_bet_half"


def test_limped_flop_t8_does_not_bet_weak_kicker():
    act = decide_pairs_ak_strategy(
        _snap(street="flop", hole=["Td", "8c"], board=["3h", "5s", "8d"], pot=6.0)
    )
    assert act.reason != "limped_top_pair_flop_bet_half"
    assert act.kind == ActionKind.CHECK


def test_limped_flop_folds_to_raise_after_half_pot_bet():
    act = decide_pairs_ak_strategy(
        _snap(
            street="flop",
            hole=["Jh", "Td"],
            board=["2c", "4d", "Th"],
            pot=15.0,
            to_call=8.0,
            hero_bet=3.0,
            villain_bet=11.0,
        )
    )
    assert act.kind == ActionKind.FOLD
    assert act.reason == "limped_top_pair_fold_raise"


def test_limped_flop_calls_small_jam_heads_up():
    act = decide_pairs_ak_strategy(
        _snap(
            street="flop",
            hole=["Jh", "Td"],
            board=["2c", "4d", "Th"],
            pot=25.0,
            to_call=5.0,
            hero_bet=10.0,
            villain_bet=15.0,
        )
    )
    assert act.kind == ActionKind.CALL
    assert act.reason == "limped_top_pair_call_small_jam"


def test_limped_turn_three_way_bets_half():
    act = decide_pairs_ak_strategy(
        _snap(
            street="turn",
            hole=["Jh", "Td"],
            board=["2c", "4d", "Th", "9s"],
            pot=12.0,
            players=3,
        )
    )
    assert act.kind == ActionKind.BET_POT_PERCENT
    assert act.raise_pot_percent == 50
    assert act.reason == "limped_top_pair_turn_bet_half"


def test_limped_turn_four_way_checks():
    act = decide_pairs_ak_strategy(
        _snap(
            street="turn",
            hole=["Jh", "Td"],
            board=["2c", "4d", "Th", "9s"],
            pot=12.0,
            players=4,
        )
    )
    assert act.kind == ActionKind.CHECK
    assert act.reason == "limped_top_pair_turn_check"


def test_limped_river_checks():
    act = decide_pairs_ak_strategy(
        _snap(
            street="river",
            hole=["Jh", "Td"],
            board=["2c", "4d", "Th", "9s", "3c"],
            pot=12.0,
        )
    )
    assert act.kind == ActionKind.CHECK
    assert act.reason == "limped_top_pair_river_check"


def test_limped_flop_four_way_folds_to_bet():
    act = decide_pairs_ak_strategy(
        _snap(
            street="flop",
            hole=["Jh", "Td"],
            board=["2c", "4d", "Th"],
            pot=8.0,
            players=4,
            to_call=2.0,
            villain_bet=2.0,
        )
    )
    assert act.kind == ActionKind.FOLD
    assert act.reason == "limped_top_pair_flop_fold_multiway"


def test_limped_flop_three_way_calls_half_pot():
    act = decide_pairs_ak_strategy(
        _snap(
            street="flop",
            hole=["Td", "8c"],
            board=["3h", "5s", "8d"],
            pot=8.0,
            players=3,
            to_call=4.0,
            villain_bet=4.0,
        )
    )
    assert act.kind == ActionKind.CALL
    assert act.reason == "limped_top_pair_flop_call_half"


def test_limped_turn_folds_to_bet():
    act = decide_pairs_ak_strategy(
        _snap(
            street="turn",
            hole=["Jh", "Td"],
            board=["2c", "4d", "Th", "9s"],
            pot=12.0,
            to_call=4.0,
            villain_bet=4.0,
        )
    )
    assert act.kind == ActionKind.FOLD
    assert act.reason == "limped_top_pair_turn_fold_bet"


def test_raised_pot_does_not_use_limped_top_pair_line():
    act = decide_pairs_ak_strategy(
        _snap(
            street="flop",
            hole=["Jh", "Td"],
            board=["2c", "4d", "Th"],
            pot=10.0,
            raised=True,
        )
    )
    assert not act.reason.startswith("limped_top_pair")
