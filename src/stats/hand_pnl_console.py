"""When to print end-of-hand P&L in the bot terminal."""


def hand_pnl_console_line(profit_chips: float, bb_size: float) -> str:
    profit_bb = profit_chips / bb_size
    if abs(profit_bb) < 0.05:
        return "★ Hand: break-even (0.0 bb)"
    if profit_chips > 0:
        return f"★ Hand: WON +{profit_bb:.1f} bb"
    return f"★ Hand: LOST {profit_bb:.1f} bb"


def hand_pnl_skip_top_up_artifact(
    *,
    saw_flop: bool,
    profit_chips: float,
    bb_size: float,
    max_pot: float,
    buy_in_excluded_chips: float,
    hero_invested_chips: float,
) -> bool:
    """Do not log/show P&L that is only a rebuy, seat leave, or table refresh."""
    bb = bb_size if bb_size > 0.01 else 0.5
    if saw_flop:
        return False
    if buy_in_excluded_chips > bb * 0.05 and abs(profit_chips + buy_in_excluded_chips) < max(
        bb * 0.35, 0.05
    ):
        return True
    if buy_in_excluded_chips > bb * 0.05 and abs(profit_chips) < bb * 0.25:
        return True
    # Large “loss” with tiny pot only when stack rebuy bookkeeping fired — not a −1bb fold.
    if (
        buy_in_excluded_chips > bb * 0.05
        and max_pot < bb * 2.0
        and hero_invested_chips < bb * 2.0
        and profit_chips < -bb * 1.1
    ):
        return True
    return False


def hand_pnl_console_visible(
    *,
    saw_flop: bool,
    profit_chips: float,
    bb_size: float,
    hero_invested_chips: float,
) -> bool:
    """Skip open folds and SB/BB blind give-ups; keep flop, steals, and preflop wars."""
    bb = bb_size if bb_size > 0.01 else 0.5
    profit_bb = profit_chips / bb
    invest_bb = hero_invested_chips / bb
    # Open folds and chopped pots are ~0 bb. saw_flop is often stale on
    # preflop folds, so hide every break-even line from the terminal.
    if abs(profit_bb) < 0.05:
        return False
    if saw_flop:
        return True
    if profit_bb > 0.05:
        return True
    # SB/BB fold preflop: at most ~one big blind lost (ignore noisy invest totals).
    if -1.05 <= profit_bb < -0.02:
        return False
    if invest_bb > 1.05:
        return True
    if profit_bb < -1.05:
        return True
    return False