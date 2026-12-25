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