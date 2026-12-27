"""Choose an empty seat to the left of the strongest qualifying opponent."""

from __future__ import annotations

import random
from dataclasses import dataclass

from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot
from src.state.seat_tracker import infer_preflop_bb

SEAT_ANCHORS = (1, 2, 3, 4, 5, 6, 7, 8)
MIN_HANDS_PLAYED = 10
MIN_STACK_BB = 20.0


@dataclass(frozen=True)
class SeatPick:
    anchor: str
    reason: str
    target_name: str | None = None
    target_anchor: str | None = None
    win_rate: float | None = None
    hands_played: int | None = None

    def console_line(self) -> str:
        if self.target_name and self.win_rate is not None and self.hands_played is not None:
            wr = f"{self.win_rate * 100:.0f}%"
            return (
                f"★ Seat: {self.anchor} — left of {self.target_name} "
                f"({wr} WR, {self.hands_played} hands)"
            )
        return f"★ Seat: {self.anchor} — {self.reason}"


def _anchor_int(anchor: str | None) -> int | None:
    if anchor is None or not str(anchor).isdigit():
        return None
    n = int(anchor)
    if n in SEAT_ANCHORS:
        return n
    return None


def _seat_is_open(seat: SeatSnapshot | None) -> bool:
    if seat is None:
        return True
    if seat.away:
        return False
    return not seat.occupied


def open_seat_anchors(snap: HandSnapshot) -> list[int]:
    open_seats: list[int] = []
    for n in SEAT_ANCHORS:
        seat = snap.seats.get(str(n))
        if _seat_is_open(seat):
            open_seats.append(n)
    return open_seats


def bb_size_for_seat_pick(
    snap: HandSnapshot, *, buy_in_chips: float | None = None
) -> float:
    bb = infer_preflop_bb(snap.seats)
    if bb is not None and bb > 0.01:
        return float(bb)
    if buy_in_chips is not None and buy_in_chips > 0:
        return float(buy_in_chips) / 100.0
    return 0.5


def _win_rate(seat: SeatSnapshot) -> float | None:
    played = seat.hands_played
    won = seat.hands_won
    if played is None or won is None or played <= 0:
        return None
    return won / played


def qualifying_target(
    snap: HandSnapshot, *, bb_size: float
) -> SeatSnapshot | None:
    """Highest win-rate opponent with 10+ hands and at least 20bb."""
    if bb_size <= 0:
        return None
    best: SeatSnapshot | None = None
    best_key: tuple[float, int, float] | None = None
    min_stack = MIN_STACK_BB * bb_size
    for seat in snap.seats.values():
        if not seat.occupied or seat.is_hero or seat.away:
            continue
        played = seat.hands_played or 0
        if played < MIN_HANDS_PLAYED:
            continue
        stack = seat.stack
        if stack is None or stack + 1e-9 < min_stack:
            continue
        wr = _win_rate(seat)
        if wr is None:
            continue
        key = (wr, played, float(stack))
        if best_key is None or key > best_key:
            best = seat
            best_key = key
    return best


def seats_left_of(target_anchor: int) -> list[int]:
    """Clockwise from the seat immediately left of target (ReBet anchors 1–8)."""
    out: list[int] = []
    for step in range(1, 8):
        out.append(((target_anchor - 1 + step) % 8) + 1)
    return out


def pick_seat(
    snap: HandSnapshot,
    *,
    buy_in_chips: float | None = None,
    rng: random.Random | None = None,
) -> SeatPick | None:
    open_seats = open_seat_anchors(snap)
    if not open_seats:
        return None
    bb = bb_size_for_seat_pick(snap, buy_in_chips=buy_in_chips)
    target = qualifying_target(snap, bb_size=bb)
    if target is not None:
        target_n = _anchor_int(target.anchor)
        if target_n is not None:
            for n in seats_left_of(target_n):
                if n in open_seats:
                    wr = _win_rate(target)
                    name = target.name or f"seat {target.anchor}"
                    return SeatPick(
                        anchor=str(n),
                        reason="left_of_target",
                        target_name=name,
                        target_anchor=target.anchor,
                        win_rate=wr,
                        hands_played=target.hands_played,
                    )
    picker = rng if rng is not None else random.Random()
    chosen = picker.choice(open_seats)
    return SeatPick(anchor=str(chosen), reason="random (no qualifying player)")
