"""When to print end-of-hand P&L in the bot terminal."""

from src.decision.action import Action, ActionKind
from src.poker.position_8max import TableLayout8
from src.state.hand_state import HandLogEvent, HandSnapshot
from src.state.seat_state import SeatSnapshot


def _fmt_amount(value: float | None) -> str | None:
    if value is None:
        return None
    return f"{float(value):.2f}"


def _preset_amount(snapshot: HandSnapshot, label: str) -> float | None:
    want = label.strip().lower()
    for preset, amount in zip(snapshot.bet_presets, snapshot.bet_preset_amounts):
        if str(preset).strip().lower() == want and amount is not None:
            return float(amount)
    return None


def _hero_wager_amount(snapshot: HandSnapshot, action: Action) -> tuple[str, float] | None:
    if action.kind == ActionKind.CALL:
        to_call = snapshot.to_call
        if to_call is not None and to_call > 0.005:
            return "call", float(to_call)
        return None
    if action.kind in (ActionKind.BET_POT_PERCENT, ActionKind.BET_HALF_POT):
        pct = action.raise_pot_percent if action.raise_pot_percent is not None else 50
        amount = _preset_amount(snapshot, f"{int(pct)}%")
        if amount is not None:
            return "bet", amount
        return None
    if action.kind == ActionKind.RAISE:
        if action.raise_to_bb is not None:
            bb = action.raise_to_bb
            label = f"{int(bb)}bb" if bb == int(bb) else f"{bb}bb"
            amount = _preset_amount(snapshot, label)
            if amount is not None:
                return "raise", amount
        if action.raise_pot_percent is not None:
            amount = _preset_amount(snapshot, f"{int(action.raise_pot_percent)}%")
            if amount is not None:
                return "raise", amount
        return None
    return None


def _layout(button_anchor: int | None) -> TableLayout8 | None:
    if button_anchor is None:
        return None
    return TableLayout8(button_anchor=button_anchor)


def seat_position_name(
    seat: SeatSnapshot,
    *,
    button_anchor: int | None,
) -> str:
    name = seat.name or seat.anchor
    layout = _layout(button_anchor)
    if layout is None:
        return name
    try:
        pos = layout.position_for_anchor(int(seat.anchor))
    except ValueError:
        pos = None
    if pos:
        return f"{pos} {name}"
    return name


def hero_position_name(
    snapshot: HandSnapshot,
    *,
    button_anchor: int | None,
) -> str | None:
    hero = next((s for s in snapshot.seats.values() if s.is_hero), None)
    if hero is None:
        return None
    layout = _layout(button_anchor)
    if layout is None:
        return None
    try:
        return layout.position_for_anchor(int(hero.anchor))
    except ValueError:
        return None


def facing_aggressor(snapshot: HandSnapshot) -> SeatSnapshot | None:
    """Seat whose street bet hero is facing, if any."""
    hero_bet = snapshot.hero_street_bet or 0.0
    best: SeatSnapshot | None = None
    best_amt = hero_bet
    for seat in snapshot.seats.values():
        if seat.is_hero or not seat.occupied:
            continue
        amt = seat.street_bet or 0.0
        if amt > best_amt + 0.02:
            best = seat
            best_amt = amt
    if best is not None:
        return best
    if snapshot.to_call is None or snapshot.to_call <= 0.005:
        return None
    raiser = snapshot.preflop_raiser_anchor
    if raiser and raiser in snapshot.seats:
        seat = snapshot.seats[raiser]
        if not seat.is_hero:
            return seat
    return None


def compact_decision_console_line(
    snapshot: HandSnapshot,
    action: Action,
    *,
    button_anchor: int | None = None,
) -> str:
    holes = " ".join(snapshot.hero_hole_cards) if snapshot.hero_hole_cards else "?"
    board = " ".join(snapshot.board_cards) if snapshot.board_cards else "—"
    parts = [
        f"→ {snapshot.street} {action.kind.value} ({action.reason})",
    ]
    hero_pos = hero_position_name(snapshot, button_anchor=button_anchor)
    if hero_pos:
        parts.append(hero_pos)
    parts.extend([holes, f"board {board}"])
    pot = _fmt_amount(snapshot.pot)
    if pot is not None:
        parts.append(f"pot {pot}")
    wager = _hero_wager_amount(snapshot, action)
    if wager is not None:
        kind, amount = wager
        parts.append(f"{kind} {_fmt_amount(amount)}")
    elif snapshot.to_call is not None and snapshot.to_call > 0.005:
        parts.append(f"to call {_fmt_amount(snapshot.to_call)}")
    aggressor = facing_aggressor(snapshot)
    if aggressor is not None and (snapshot.to_call or 0.0) > 0.005:
        who = seat_position_name(aggressor, button_anchor=button_anchor)
        amt = _fmt_amount(aggressor.street_bet or snapshot.opponent_bet)
        if amt:
            parts.append(f"vs {who} {amt}")
        else:
            parts.append(f"vs {who}")
    return " | ".join(parts)


def compact_seat_action_console_line(
    snapshot: HandSnapshot,
    event: HandLogEvent,
    *,
    button_anchor: int | None = None,
) -> str | None:
    """Opponent bet / raise / call with position, for the compact log."""
    if event.event != "seat_action" or not event.seat_anchor:
        return None
    kind = (event.action_kind or "").lower()
    if kind not in ("bet", "raise", "call"):
        return None
    seat = snapshot.seats.get(event.seat_anchor)
    if seat is None or seat.is_hero:
        return None
    who = seat_position_name(seat, button_anchor=button_anchor)
    amount = event.seat_street_bet
    if amount is None:
        amount = seat.street_bet
    if amount is not None and amount > 0.005:
        return f"  {who} {kind} {amount:.2f}"
    return f"  {who} {kind}"


def showdown_villain_hands(
    snapshot: HandSnapshot,
    *,
    button_anchor: int | None = None,
) -> list[tuple[str, list[str]]]:
    """Opponent hole cards that are face-up, named by position and seat."""
    found: list[tuple[str, list[str]]] = []
    seen: set[str] = set()
    for seat in snapshot.seats.values():
        if seat.is_hero or len(seat.hole_cards) < 2:
            continue
        name = seat_position_name(seat, button_anchor=button_anchor)
        cards = list(seat.hole_cards[:2])
        key = f"{name}:{' '.join(cards)}"
        if key in seen:
            continue
        seen.add(key)
        found.append((name, cards))
    if not found and len(snapshot.opponent_hole_cards) >= 2:
        found.append(("villain", list(snapshot.opponent_hole_cards[:2])))
    return found


def compact_showdown_console_line(
    villains: list[tuple[str, list[str]]],
) -> str | None:
    if not villains:
        return None
    bits = [f"{name} {' '.join(cards)}" for name, cards in villains if len(cards) >= 2]
    if not bits:
        return None
    return "★ Showdown: " + " · ".join(bits)


def hand_pnl_console_line(
    profit_chips: float,
    bb_size: float,
    hole_cards: list[str] | None = None,
) -> str:
    profit_bb = profit_chips / bb_size
    if abs(profit_bb) < 0.05:
        line = "★ Hand: break-even (0.0 bb)"
    elif profit_chips > 0:
        line = f"★ Hand: WON +{profit_bb:.1f} bb"
    else:
        line = f"★ Hand: LOST {profit_bb:.1f} bb"
    holes = " ".join(c for c in (hole_cards or []) if c)
    if holes:
        return f"{line} | {holes}"
    return line


def compact_preflop_fold_console_visible(
    *,
    reason: str,
    preflop_3bet: bool,
    raised_this_hand: bool,
) -> bool:
    """Show a preflop fold in the compact log when it is a fold to a 3-bet."""
    if preflop_3bet or raised_this_hand:
        return True
    r = (reason or "").lower()
    return "3bet" in r or "3_bet" in r


def compact_preflop_recap_at_hand_end(
    *,
    played_postflop: bool,
    preflop_lines: list[str],
) -> bool:
    """Print buffered preflop action when hero never acted after the flop."""
    return (not played_postflop) and bool(preflop_lines)


def compact_pnl_hole_cards(
    *,
    played_postflop: bool,
    hole_cards: list[str] | None,
) -> list[str] | None:
    """Show hole cards on the P&L line when the compact log never reached postflop."""
    if played_postflop:
        return None
    holes = [c for c in (hole_cards or []) if c]
    return holes or None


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