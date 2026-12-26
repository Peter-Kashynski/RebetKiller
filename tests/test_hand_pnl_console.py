from src.stats.hand_pnl_console import (
    hand_pnl_console_line,
    hand_pnl_console_visible,
)


def test_console_line_no_chips_suffix():
    assert hand_pnl_console_line(-1.75, 0.5) == "★ Hand: LOST -3.5 bb"
    assert hand_pnl_console_line(2.0, 0.5) == "★ Hand: WON +4.0 bb"


def test_hide_open_fold_and_blind_giveups():
    bb = 0.5
    assert not hand_pnl_console_visible(
        saw_flop=False, profit_chips=0.0, bb_size=bb, hero_invested_chips=0.0
    )
    assert not hand_pnl_console_visible(
        saw_flop=False, profit_chips=-0.25, bb_size=bb, hero_invested_chips=0.25
    )
    assert not hand_pnl_console_visible(
        saw_flop=False, profit_chips=-0.5, bb_size=bb, hero_invested_chips=0.5
    )
    # Invest tracking can overshoot; still hide blind-level preflop loss.
    assert not hand_pnl_console_visible(
        saw_flop=False, profit_chips=-0.5, bb_size=bb, hero_invested_chips=2.0
    )
    assert not hand_pnl_console_visible(
        saw_flop=False, profit_chips=-1.0, bb_size=1.0, hero_invested_chips=2.0
    )


def test_show_preflop_steal_and_call_fold_wars():
    bb = 0.5
    assert hand_pnl_console_visible(
        saw_flop=False, profit_chips=1.5, bb_size=bb, hero_invested_chips=1.0
    )
    assert hand_pnl_console_visible(
        saw_flop=False, profit_chips=-3.0, bb_size=bb, hero_invested_chips=3.0
    )
    assert not hand_pnl_console_visible(
        saw_flop=True, profit_chips=0.0, bb_size=bb, hero_invested_chips=0.0
    )