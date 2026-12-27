from src.stats.strategy_pnl import _sanitize_logged_hand_pnl


def test_legacy_huge_spike_zeroed():
    chips, bb = _sanitize_logged_hand_pnl(
        {
            "profit_chips": 177.75,
            "profit_bb": 177.75,
            "bb_size": 1.0,
        }
    )
    assert chips == 0.0
    assert bb == 0.0


def test_tiny_max_pot_does_not_cap_big_win():
    chips, bb = _sanitize_logged_hand_pnl(
        {
            "profit_chips": 43.16,
            "profit_bb": 86.32,
            "bb_size": 0.5,
            "hand_max_pot": 0.75,
            "hero_stack_start": 75.72,
            "hero_stack_end": 118.88,
            "buy_in_excluded_chips": 0.0,
        }
    )
    assert chips == 43.16
    assert bb == 86.32


def test_zero_max_pot_does_not_erase_win():
    chips, bb = _sanitize_logged_hand_pnl(
        {
            "profit_chips": 37.82,
            "profit_bb": 75.64,
            "bb_size": 0.5,
            "hand_max_pot": 0.0,
            "hero_stack_start": 30.0,
            "hero_stack_end": 67.82,
            "buy_in_excluded_chips": 0.0,
        }
    )
    assert chips == 37.82
    assert bb == 75.64


def test_legacy_real_win_kept():
    chips, bb = _sanitize_logged_hand_pnl(
        {
            "profit_chips": 24.85,
            "profit_bb": 49.7,
            "bb_size": 0.5,
        }
    )
    assert chips == 24.85
    assert bb == 49.7


def test_table_leave_stack_drop_not_counted_as_fold_loss():
    chips, bb = _sanitize_logged_hand_pnl(
        {
            "profit_chips": -49.25,
            "profit_bb": -98.5,
            "bb_size": 0.5,
            "hand_max_pot": 9.0,
            "hero_invested_chips": 0.0,
            "hero_stack_start": 99.25,
            "hero_stack_end": 50.0,
            "buy_in_excluded_chips": 0.0,
            "hero_saw_flop": True,
        }
    )
    assert chips == 0.0
    assert bb == 0.0


def test_real_all_in_loss_kept():
    chips, bb = _sanitize_logged_hand_pnl(
        {
            "profit_chips": -20.0,
            "profit_bb": -40.0,
            "bb_size": 0.5,
            "hand_max_pot": 42.0,
            "hero_invested_chips": 20.0,
            "hero_stack_start": 50.0,
            "hero_stack_end": 30.0,
            "buy_in_excluded_chips": 0.0,
            "hero_saw_flop": True,
        }
    )
    assert chips == -20.0
    assert bb == -40.0