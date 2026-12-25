from __future__ import annotations

from dataclasses import dataclass, field

from src.state.hand_state import HandLogEvent, HandSnapshot
from src.state.seat_state import SeatSnapshot


@dataclass
class _LoggedAction:
    seat_anchor: str | None
    seat_name: str | None
    is_hero: bool
    kind: str
    amount: float | None
    text: str


def format_action_line(
    *,
    seat_anchor: str | None,
    seat_name: str | None,
    is_hero: bool,
    kind: str,
    amount: float | None,
) -> str:
    who = "You" if is_hero else _seat_label(seat_anchor, seat_name)
    k = kind.lower()
    if k == "check":
        return f"{who} — check"
    if k == "fold":
        return f"{who} — fold"
    if k == "post_sb":
        if amount is not None:
            return f"{who} — posts SB {format_pot_amount(amount)}"
        return f"{who} — posts SB"
    if k == "post_bb":
        if amount is not None:
            return f"{who} — posts BB {format_pot_amount(amount)}"
        return f"{who} — posts BB"
    if k == "call":
        if amount is not None:
            return f"{who} — call to {format_pot_amount(amount)}"
        return f"{who} — call"
    if k == "bet":
        if amount is not None:
            return f"{who} — bet to {format_pot_amount(amount)}"
        return f"{who} — bet"
    if k == "raise":
        if amount is not None:
            return f"{who} — raise to {format_pot_amount(amount)}"
        return f"{who} — raise"
    return f"{who} — {k}"


def format_pot_amount(value: float) -> str:
    if abs(value - round(value)) < 0.01:
        return str(int(round(value)))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _seat_label(anchor: str | None, name: str | None) -> str:
    if name:
        return name
    if anchor:
        return f"Seat {anchor}"
    return "Seat ?"


def _hero_seat(snap: HandSnapshot) -> SeatSnapshot | None:
    for seat in snap.seats.values():
        if seat.is_hero:
            return seat
    return None


def betting_round_quiescent(snap: HandSnapshot) -> bool:
    if snap.hero_to_act or snap.acting_seat_anchor:
        return False
    active = [s for s in snap.seats.values() if s.occupied and not s.folded]
    if len(active) < 2:
        return False
    bets = [s.street_bet if s.street_bet is not None else 0.0 for s in active]
    return max(bets) - min(bets) < 0.02


@dataclass
class StreetActionLog:
    """Accumulates per-street seat actions; closes with → pot N."""

    _street_key: str | None = None
    _lines: list[_LoggedAction] = field(default_factory=list)
    _segment_closed: bool = False
    _last_pot: float | None = None
    _dedupe: set[tuple] = field(default_factory=set)

    def ingest(
        self,
        snap: HandSnapshot,
        events: list[HandLogEvent],
    ) -> list[HandLogEvent]:
        out: list[HandLogEvent] = []
        street_key = f"{snap.street}:{snap.board_card_count}"

        if self._street_key is not None and street_key != self._street_key:
            out.extend(self._close_segment(snap, force=True))

        if street_key != self._street_key:
            self._street_key = street_key
            self._lines.clear()
            self._segment_closed = False
            self._dedupe.clear()

        if snap.pot is not None:
            self._last_pot = snap.pot

        for ev in events:
            added = self._try_add_from_event(ev, snap)
            if added:
                self._segment_closed = False
                out.extend(added)

        if (
            self._lines
            and not self._segment_closed
            and betting_round_quiescent(snap)
        ):
            out.extend(self._close_segment(snap, force=False))

        return out

    def flush_hand_end(self, snap: HandSnapshot) -> list[HandLogEvent]:
        return self._close_segment(snap, force=True)

    def _close_segment(
        self, snap: HandSnapshot, *, force: bool
    ) -> list[HandLogEvent]:
        if not self._lines:
            self._segment_closed = bool(force)
            return []
        if self._segment_closed and not force:
            return []

        out: list[HandLogEvent] = []
        street = self._street_key.split(":")[0] if self._street_key else snap.street
        board_count = (
            int(self._street_key.split(":")[1])
            if self._street_key and ":" in self._street_key
            else snap.board_card_count
        )
        pot = snap.pot if snap.pot is not None else self._last_pot

        if self._lines:
            texts = [ln.text for ln in self._lines]
            out.append(
                HandLogEvent(
                    event="street_action_complete",
                    street=street,
                    board_card_count=board_count,
                    pot=pot,
                    hero_to_act=snap.hero_to_act,
                    action_labels=list(snap.action_labels),
                    board_cards=list(snap.board_cards),
                    action_line="\n".join(texts),
                )
            )

        if pot is not None and self._lines:
            pot_line = f"→ pot {format_pot_amount(pot)}"
            out.append(
                HandLogEvent(
                    event="street_pot",
                    street=street,
                    board_card_count=board_count,
                    pot=pot,
                    hero_to_act=snap.hero_to_act,
                    action_labels=list(snap.action_labels),
                    action_line=pot_line,
                )
            )

        self._lines.clear()
        self._segment_closed = True
        self._dedupe.clear()
        return out

    def _try_add_from_event(
        self, ev: HandLogEvent, snap: HandSnapshot
    ) -> list[HandLogEvent]:
        out: list[HandLogEvent] = []

        if ev.event == "seat_action" and ev.action_kind:
            if ev.action_kind == "put":
                return out
            is_hero = self._event_is_hero(ev, snap)
            key = (
                ev.seat_anchor,
                ev.action_kind,
                ev.seat_street_bet,
                ev.street,
                ev.board_card_count,
            )
            if key in self._dedupe:
                return out
            self._dedupe.add(key)
            text = format_action_line(
                seat_anchor=ev.seat_anchor,
                seat_name=ev.seat_name,
                is_hero=is_hero,
                kind=ev.action_kind,
                amount=ev.seat_street_bet,
            )
            self._lines.append(
                _LoggedAction(
                    seat_anchor=ev.seat_anchor,
                    seat_name=ev.seat_name,
                    is_hero=is_hero,
                    kind=ev.action_kind,
                    amount=ev.seat_street_bet,
                    text=text,
                )
            )
            out.append(
                _line_event(snap, ln=self._lines[-1])
            )
            return out

        if ev.event == "hero_checked" and not self._hero_has_seat_action_path(snap):
            key = ("hero", "check", None, ev.street, ev.board_card_count)
            if key in self._dedupe:
                return out
            self._dedupe.add(key)
            hero = _hero_seat(snap)
            text = format_action_line(
                seat_anchor=hero.anchor if hero else None,
                seat_name=hero.name if hero else None,
                is_hero=True,
                kind="check",
                amount=None,
            )
            self._lines.append(
                _LoggedAction(
                    seat_anchor=hero.anchor if hero else None,
                    seat_name=hero.name if hero else None,
                    is_hero=True,
                    kind="check",
                    amount=None,
                    text=text,
                )
            )
            out.append(_line_event(snap, ln=self._lines[-1]))
            return out

        if ev.event == "hero_folded" and not self._hero_has_seat_action_path(snap):
            key = ("hero", "fold", None, ev.street, ev.board_card_count)
            if key in self._dedupe:
                return out
            self._dedupe.add(key)
            hero = _hero_seat(snap)
            text = format_action_line(
                seat_anchor=hero.anchor if hero else None,
                seat_name=hero.name if hero else None,
                is_hero=True,
                kind="fold",
                amount=None,
            )
            self._lines.append(
                _LoggedAction(
                    seat_anchor=hero.anchor if hero else None,
                    seat_name=hero.name if hero else None,
                    is_hero=True,
                    kind="fold",
                    amount=None,
                    text=text,
                )
            )
            out.append(_line_event(snap, ln=self._lines[-1]))
            return out

        if ev.event == "hero_street_bet_changed" and not snap.seats:
            amount = snap.hero_street_bet
            kind = "bet"
            if snap.to_call and amount and amount > snap.to_call:
                kind = "raise"
            elif snap.check_call_mode == "call":
                kind = "call"
            key = ("hero", kind, amount, ev.street, ev.board_card_count)
            if key in self._dedupe:
                return out
            self._dedupe.add(key)
            text = format_action_line(
                seat_anchor=None,
                seat_name=None,
                is_hero=True,
                kind=kind,
                amount=amount,
            )
            self._lines.append(
                _LoggedAction(
                    seat_anchor=None,
                    seat_name=None,
                    is_hero=True,
                    kind=kind,
                    amount=amount,
                    text=text,
                )
            )
            out.append(_line_event(snap, ln=self._lines[-1]))
            return out

        return out

    def _event_is_hero(self, ev: HandLogEvent, snap: HandSnapshot) -> bool:
        if ev.seat_anchor and ev.seat_anchor in snap.seats:
            return snap.seats[ev.seat_anchor].is_hero
        hero = _hero_seat(snap)
        return hero is not None and ev.seat_anchor == hero.anchor

    def _hero_has_seat_action_path(self, snap: HandSnapshot) -> bool:
        return bool(snap.seats)

    def reset_hand(self) -> None:
        self._street_key = None
        self._lines.clear()
        self._segment_closed = False
        self._dedupe.clear()
        self._last_pot = None


def _line_event(snap: HandSnapshot, *, ln: _LoggedAction) -> HandLogEvent:
    return HandLogEvent(
        event="action_log_line",
        street=snap.street,
        board_card_count=snap.board_card_count,
        pot=snap.pot,
        hero_to_act=snap.hero_to_act,
        action_labels=list(snap.action_labels),
        seat_anchor=ln.seat_anchor,
        seat_name=ln.seat_name,
        seat_street_bet=ln.amount,
        action_kind=ln.kind,
        action_line=ln.text,
    )