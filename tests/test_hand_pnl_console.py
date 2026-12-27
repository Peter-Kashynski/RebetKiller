from src.stats.hand_pnl_console import (
    hand_pnl_console_visible,
    hand_pnl_skip_top_up_artifact,
)


def test_skip_after_buy_in_excluded_near_zero():
    assert hand_pnl_skip_top_up_artifact(
        saw_flop=False,
        profit_chips=-0.1,
        bb_size=0.5,
        max_pot=0.75,
        buy_in_excluded_chips=2.75,
        hero_invested_chips=0.0,
    )


def test_skip_no_flop_rebuy_bookkeeping_fake_loss():
    assert hand_pnl_skip_top_up_artifact(
        saw_flop=False,
        profit_chips=-3.5,
        bb_size=0.5,
        max_pot=0.75,
        buy_in_excluded_chips=3.0,
        hero_invested_chips=0.25,
    )


def test_do_not_skip_bb_preflop_fold():
    assert not hand_pnl_skip_top_up_artifact(
        saw_flop=False,
        profit_chips=-0.5,
        bb_size=0.5,
        max_pot=1.0,
        buy_in_excluded_chips=0.0,
        hero_invested_chips=0.5,
    )


def test_do_not_skip_flop_hand():
    assert not hand_pnl_skip_top_up_artifact(
        saw_flop=True,
        profit_chips=-7.0,
        bb_size=0.5,
        max_pot=10.0,
        buy_in_excluded_chips=0.0,
        hero_invested_chips=5.0,
    )


def test_hide_break_even_open_fold_even_if_saw_flop_stale():
    assert not hand_pnl_console_visible(
        saw_flop=True,
        profit_chips=0.0,
        bb_size=0.5,
        hero_invested_chips=0.0,
    )


def test_hide_blind_fold_show_real_loss():
    assert not hand_pnl_console_visible(
        saw_flop=False,
        profit_chips=-0.5,
        bb_size=0.5,
        hero_invested_chips=0.5,
    )
    assert hand_pnl_console_visible(
        saw_flop=True,
        profit_chips=-3.0,
        bb_size=0.5,
        hero_invested_chips=6.0,
    )