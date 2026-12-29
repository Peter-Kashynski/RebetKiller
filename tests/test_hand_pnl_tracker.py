from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot
from src.state.tracker import HandTracker


def _snap(*, stack: float, hero_folded: bool = False) -> HandSnapshot:
    return HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=1.5,
        hero_to_act=False,
        action_labels=[],
        check_call_mode=None,
        hero_folded=hero_folded,
        seats={
            "s7": SeatSnapshot(
                anchor="s7",
                occupied=True,
                is_hero=True,
                stack=stack,
            )
        },
        occupied_seat_count=6,
    )


def test_buy_in_after_fold_not_counted_as_profit():
    tracker = HandTracker()
    tracker._hand_open = True
    tracker._track_hero_hand_pnl_stack(_snap(stack=20.5))
    tracker.last_hero_folded = True
    tracker._track_hero_hand_pnl_stack(_snap(stack=20.5, hero_folded=True))
    tracker._track_hero_hand_pnl_stack(_snap(stack=24.5, hero_folded=True))
    assert tracker.hand_pnl_buy_in_chips == 4.0
    assert tracker.hero_hand_profit_chips(24.5) == 0.0


def test_won_hand_profit_unchanged():
    tracker = HandTracker()
    tracker._hand_open = True
    tracker._track_hero_hand_pnl_stack(_snap(stack=20.0))
    tracker._track_hero_hand_pnl_stack(_snap(stack=28.0, hero_folded=False))
    assert tracker.hand_pnl_buy_in_chips == 0.0
    assert tracker.hero_hand_profit_chips(28.0) == 8.0


def test_rebuy_spike_capped_by_pot_at_hand_end():
    tracker = HandTracker()
    tracker._hand_open = True
    tracker.hand_pnl_stack_open = 22.0
    tracker.hand_pnl_max_pot = 4.0
    tracker.hand_pnl_total_invested = 0.25
    tracker.last_hero_folded = True
    assert tracker.hero_hand_profit_chips(200.0, bb_size=1.0) == 0.0
    assert tracker.hand_pnl_buy_in_chips >= 178.0


def test_big_win_under_pot_cap_unchanged():
    tracker = HandTracker()
    tracker._hand_open = True
    tracker.hand_pnl_stack_open = 20.75
    tracker.hand_pnl_max_pot = 33.0
    tracker.hand_pnl_total_invested = 20.0
    tracker.last_hero_folded = False
    profit = tracker.hero_hand_profit_chips(45.6, bb_size=0.5)
    assert profit is not None
    assert abs(profit - 24.85) < 0.02


def test_folded_lost_blinds():
    tracker = HandTracker()
    tracker._hand_open = True
    tracker._track_hero_hand_pnl_stack(_snap(stack=20.0))
    tracker.last_hero_folded = True
    tracker._track_hero_hand_pnl_stack(_snap(stack=19.5, hero_folded=True))
    assert tracker.hand_pnl_buy_in_chips == 0.0
    assert tracker.hero_hand_profit_chips(19.5) == -0.5


def test_turn_update_survives_empty_seats_after_table_leave():
    tracker = HandTracker()
    snap = HandSnapshot(
        street="turn",
        board_card_count=4,
        pot=6.0,
        hero_to_act=False,
        action_labels=[],
        check_call_mode=None,
        board_cards=["3d", "3h", "3s", "Ah"],
        hero_hole_cards=["8c", "9c"],
        seats={},
        occupied_seat_count=0,
    )
    tracker.update(snap)
    stable, _events = tracker.update(snap)
    assert stable.street == "turn"


def _street_snap(
    *,
    street: str,
    board_count: int,
    board_cards: list[str],
    street_bet: float = 0.0,
    pot: float = 6.0,
) -> HandSnapshot:
    return HandSnapshot(
        street=street,
        board_card_count=board_count,
        pot=pot,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        board_cards=board_cards,
        hero_hole_cards=["4s", "4h"],
        hero_street_bet=street_bet,
        seats={
            "2": SeatSnapshot(
                anchor="2",
                occupied=True,
                is_hero=True,
                stack=80.0,
                street_bet=street_bet,
            )
        },
        occupied_seat_count=2,
    )


def _stabilize(tracker: HandTracker, snap: HandSnapshot) -> HandSnapshot:
    tracker.update(snap)
    stable, _events = tracker.update(snap)
    return stable


def test_limped_set_flop_bet_is_not_marked_check_through():
    tracker = HandTracker()
    flop = _street_snap(
        street="flop",
        board_count=3,
        board_cards=["4d", "Kc", "Js"],
        street_bet=6.0,
        pot=12.0,
    )
    _stabilize(tracker, flop)
    tracker.note_premium_top_set_flop_action(
        reason="set_flop_limped_bet", street="flop"
    )
    turn = _street_snap(
        street="turn",
        board_count=4,
        board_cards=["4d", "Kc", "Js", "5h"],
        pot=18.0,
    )
    stable = _stabilize(tracker, turn)
    assert stable.premium_top_set_flop_line == "bet"


def _ak_hu_snap(
    *,
    street: str,
    board_count: int,
    board_cards: list[str],
    pot: float,
    street_bet: float | None = None,
) -> HandSnapshot:
    return HandSnapshot(
        street=street,
        board_card_count=board_count,
        pot=pot,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        board_cards=board_cards,
        hero_hole_cards=["Kc", "Ah"],
        hero_street_bet=street_bet,
        seats={
            "1": SeatSnapshot(
                anchor="1",
                occupied=True,
                is_hero=True,
                stack=21.5,
                street_bet=street_bet,
            ),
            "7": SeatSnapshot(
                anchor="7",
                occupied=True,
                is_hero=False,
                stack=4.13,
                street_bet=street_bet,
            ),
        },
        occupied_seat_count=2,
    )


def test_leftover_preflop_bets_do_not_mark_flop_as_bet():
    tracker = HandTracker()
    preflop = _ak_hu_snap(
        street="preflop",
        board_count=0,
        board_cards=[],
        pot=7.0,
        street_bet=3.0,
    )
    _stabilize(tracker, preflop)
    flop_leftover = _ak_hu_snap(
        street="flop",
        board_count=3,
        board_cards=["8c", "10h", "4s"],
        pot=7.0,
        street_bet=3.0,
    )
    _stabilize(tracker, flop_leftover)
    flop_clear = _ak_hu_snap(
        street="flop",
        board_count=3,
        board_cards=["8c", "10h", "4s"],
        pot=7.0,
    )
    _stabilize(tracker, flop_clear)
    turn = _ak_hu_snap(
        street="turn",
        board_count=4,
        board_cards=["8c", "10h", "4s", "2c"],
        pot=7.0,
    )
    stable = _stabilize(tracker, turn)
    assert stable.premium_top_set_flop_line == "check_check"


def test_real_flop_bet_after_leftover_preflop_bets_still_marks_bet():
    tracker = HandTracker()
    preflop = _ak_hu_snap(
        street="preflop",
        board_count=0,
        board_cards=[],
        pot=7.0,
        street_bet=3.0,
    )
    _stabilize(tracker, preflop)
    flop_leftover = _ak_hu_snap(
        street="flop",
        board_count=3,
        board_cards=["8c", "10h", "4s"],
        pot=7.0,
        street_bet=3.0,
    )
    _stabilize(tracker, flop_leftover)
    flop_bet = _ak_hu_snap(
        street="flop",
        board_count=3,
        board_cards=["8c", "10h", "4s"],
        pot=10.5,
        street_bet=3.5,
    )
    _stabilize(tracker, flop_bet)
    turn = _ak_hu_snap(
        street="turn",
        board_count=4,
        board_cards=["8c", "10h", "4s", "2c"],
        pot=10.5,
    )
    stable = _stabilize(tracker, turn)
    assert stable.premium_top_set_flop_line == "bet"


def test_limped_flop_check_through_still_marks_check_check():
    tracker = HandTracker()
    flop = _street_snap(
        street="flop",
        board_count=3,
        board_cards=["4d", "Kc", "Js"],
        pot=6.0,
    )
    _stabilize(tracker, flop)
    turn = _street_snap(
        street="turn",
        board_count=4,
        board_cards=["4d", "Kc", "Js", "5h"],
        pot=6.0,
    )
    stable = _stabilize(tracker, turn)
    assert stable.premium_top_set_flop_line == "check_check"


def test_preflop_fold_does_not_count_as_seeing_the_flop():
    tracker = HandTracker()
    preflop = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=3.75,
        hero_to_act=False,
        action_labels=[],
        check_call_mode=None,
        hero_hole_cards=["5h", "7h"],
        hero_folded=False,
        seats={
            "8": SeatSnapshot(
                anchor="8",
                occupied=True,
                is_hero=True,
                stack=84.73,
            )
        },
        occupied_seat_count=7,
    )
    tracker.update(preflop)
    tracker.update(preflop)
    folded = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=13.12,
        hero_to_act=False,
        action_labels=[],
        check_call_mode=None,
        hero_hole_cards=["5h", "7h"],
        hero_folded=True,
        seats={
            "8": SeatSnapshot(
                anchor="8",
                occupied=True,
                is_hero=True,
                stack=82.73,
            )
        },
        occupied_seat_count=7,
    )
    tracker.update(folded)
    tracker.update(folded)
    flop_after_fold = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=13.12,
        hero_to_act=False,
        action_labels=[],
        check_call_mode=None,
        board_cards=["Js", "Qh", "Ks"],
        hero_hole_cards=["5h", "7h"],
        hero_folded=False,
        seats={
            "8": SeatSnapshot(
                anchor="8",
                occupied=True,
                is_hero=True,
                stack=82.73,
            )
        },
        occupied_seat_count=7,
    )
    tracker.update(flop_after_fold)
    tracker.update(flop_after_fold)
    assert tracker.hero_folded_this_hand
    assert not tracker.hero_saw_flop


def test_table_leave_stack_drop_not_a_hand_loss():
    tracker = HandTracker()
    tracker._hand_open = True
    tracker.hand_pnl_stack_open = 99.25
    tracker.hand_pnl_max_pot = 9.0
    tracker.hand_pnl_total_invested = 0.0
    tracker.last_hero_folded = True
    assert tracker.hero_hand_profit_chips(50.0, bb_size=0.5) == 0.0