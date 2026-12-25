from __future__ import annotations

from dataclasses import dataclass, field

from src.state.blinds import blind_post_kind, infer_preflop_sb
from src.state.hand_state import HandLogEvent
from src.state.seat_state import SeatSnapshot


def facing_street_bet_max(
    seats: dict[str, SeatSnapshot], *, exclude_anchor: str
) -> float:
    best = 0.0
    for anchor, seat in seats.items():
        if anchor == exclude_anchor or not seat.occupied or seat.folded:
            continue
        if seat.street_bet is not None and seat.street_bet > best:
            best = seat.street_bet
    return best


def infer_preflop_bb(seats: dict[str, SeatSnapshot]) -> float | None:
    """Big blind amount — not the current table maximum (raises are larger than BB)."""
    posts = [
        s.street_bet
        for s in seats.values()
        if s.occupied
        and not s.folded
        and s.street_bet is not None
        and s.street_bet > 0
    ]
    if not posts:
        return None
    uniq = sorted(set(posts))
    if len(uniq) == 1:
        return uniq[0]
    # SB + BB at the bottom of the ladder (e.g. 1/2), even when others raised.
    if uniq[0] * 2 >= uniq[1] - 0.02:
        return uniq[1]
    # Raised pot without SB visible in posts (e.g. 2 then 6): BB is the small tier.
    if uniq[0] * 2 <= uniq[1] + 0.02:
        return uniq[0]
    return uniq[1]


def classify_street_bet_action(
    *,
    new_bet: float,
    prev_bet: float | None,
    facing_max: float,
    street: str = "preflop",
    bb: float | None = None,
) -> str:
    """Map chip count in front of seat to bet / call / raise (best-effort)."""
    prior = prev_bet if prev_bet is not None else 0.0
    preflop = street == "preflop"

    if preflop and bb and prior < 0.01:
        sb = infer_preflop_sb(bb)
        if sb is not None and abs(new_bet - sb) < 0.02 and facing_max < sb + 0.02:
            return "post_sb"
        if (
            abs(new_bet - bb) < 0.02
            and facing_max > 0
            and sb is not None
            and facing_max <= sb + 0.02
        ):
            return "post_bb"

    if new_bet <= prior + 0.009:
        if preflop and bb and abs(prior - bb) < 0.02 and abs(new_bet - bb) < 0.02:
            return "check"
        return "put"

    if preflop and bb and new_bet <= bb + 0.02:
        if facing_max <= bb + 0.02:
            return "call"
        if new_bet > facing_max + 0.009 and facing_max < bb:
            return "call"

    if facing_max <= 0.009:
        return "bet"
    if new_bet > facing_max + 0.009:
        if preflop and bb and new_bet <= bb + 0.02:
            return "call"
        return "raise"
    if abs(new_bet - facing_max) < 0.02:
        return "call"
    return "call"


@dataclass
class SeatRosterTracker:
    """Per-seat watchers for occupied anchors (stack present)."""

    last_street_key: str = "preflop:0"
    last_acting_anchor: str | None = None
    _prev: dict[str, SeatSnapshot] = field(default_factory=dict)
    _last_street_bet: dict[str, float | None] = field(default_factory=dict)
    _last_folded: dict[str, bool] = field(default_factory=dict)
    _last_checked: dict[str, bool] = field(default_factory=dict)
    _stale_uniform_bet: float | None = None
    _pending_blind_seed: bool = False

    def update(
        self,
        seats: dict[str, SeatSnapshot],
        *,
        street: str,
        board_count: int,
        pot: float | None,
        hero_to_act: bool,
        action_labels: list[str],
    ) -> list[HandLogEvent]:
        events: list[HandLogEvent] = []
        events.extend(
            self._maybe_seed_blind_posts(
                seats,
                street=street,
                board_count=board_count,
                pot=pot,
                hero_to_act=hero_to_act,
                action_labels=action_labels,
            )
        )
        street_key = f"{street}:{board_count}"
        if street_key != self.last_street_key:
            self._last_checked = {}
            self._last_street_bet = {}
            self._stale_uniform_bet = None
            self.last_street_key = street_key

        acting = None
        for anchor in sorted(seats.keys(), key=lambda a: int(a) if a.isdigit() else 0):
            seat = seats[anchor]
            if seat.acting:
                acting = anchor
                break
        if acting != self.last_acting_anchor:
            if acting is not None:
                events.append(
                    _seat_event(
                        "acting_seat_changed",
                        seat=seats[acting],
                        street=street,
                        board_count=board_count,
                        pot=pot,
                        hero_to_act=hero_to_act,
                        action_labels=action_labels,
                    )
                )
            self.last_acting_anchor = acting

        for anchor, seat in seats.items():
            prev = self._prev.get(anchor)
            if seat.occupied:
                if prev is None or not prev.occupied:
                    events.append(
                        _seat_event(
                            "seat_occupied",
                            seat=seat,
                            street=street,
                            board_count=board_count,
                            pot=pot,
                            hero_to_act=hero_to_act,
                            action_labels=action_labels,
                        )
                    )
            else:
                if prev is not None and prev.occupied:
                    events.append(
                        _seat_event(
                            "seat_vacant",
                            seat=prev,
                            street=street,
                            board_count=board_count,
                            pot=pot,
                            hero_to_act=hero_to_act,
                            action_labels=action_labels,
                        )
                    )
                self._prev[anchor] = seat
                continue

            if prev is not None and seat.stack is not None and prev.stack is not None:
                if abs(seat.stack - prev.stack) >= 0.01:
                    events.append(
                        _seat_event(
                            "seat_stack_changed",
                            seat=seat,
                            street=street,
                            board_count=board_count,
                            pot=pot,
                            hero_to_act=hero_to_act,
                            action_labels=action_labels,
                        )
                    )

            last_bet = self._last_street_bet.get(anchor)
            bet = seat.street_bet
            if seat.folded:
                self._last_street_bet[anchor] = bet
            elif bet is not None and (last_bet is None or abs(bet - last_bet) >= 0.01):
                if self._is_stale_carryover_bet(seats, board_count, bet, last_bet):
                    continue
                facing = facing_street_bet_max(seats, exclude_anchor=anchor)
                bb = infer_preflop_bb(seats) if street == "preflop" else None
                kind = classify_street_bet_action(
                    new_bet=bet,
                    prev_bet=last_bet,
                    facing_max=facing,
                    street=street,
                    bb=bb,
                )
                events.append(
                    _seat_event(
                        "seat_action",
                        seat=seat,
                        street=street,
                        board_count=board_count,
                        pot=pot,
                        hero_to_act=hero_to_act,
                        action_labels=action_labels,
                        action_kind=kind,
                    )
                )
                events.append(
                    _seat_event(
                        "seat_street_bet_changed",
                        seat=seat,
                        street=street,
                        board_count=board_count,
                        pot=pot,
                        hero_to_act=hero_to_act,
                        action_labels=action_labels,
                        action_kind=kind,
                    )
                )
                self._last_street_bet[anchor] = bet
            elif bet is None and last_bet is not None:
                self._last_street_bet[anchor] = None

            was_folded = self._last_folded.get(anchor, False)
            if seat.folded and not was_folded:
                events.append(
                    _seat_event(
                        "seat_action",
                        seat=seat,
                        street=street,
                        board_count=board_count,
                        pot=pot,
                        hero_to_act=hero_to_act,
                        action_labels=action_labels,
                        action_kind="fold",
                    )
                )
                events.append(
                    _seat_event(
                        "seat_folded",
                        seat=seat,
                        street=street,
                        board_count=board_count,
                        pot=pot,
                        hero_to_act=hero_to_act,
                        action_labels=action_labels,
                        action_kind="fold",
                    )
                )
            self._last_folded[anchor] = seat.folded

            was_checked = self._last_checked.get(anchor, False)
            if seat.checked and not was_checked and not seat.folded:
                events.append(
                    _seat_event(
                        "seat_action",
                        seat=seat,
                        street=street,
                        board_count=board_count,
                        pot=pot,
                        hero_to_act=hero_to_act,
                        action_labels=action_labels,
                        action_kind="check",
                    )
                )
                events.append(
                    _seat_event(
                        "seat_checked",
                        seat=seat,
                        street=street,
                        board_count=board_count,
                        pot=pot,
                        hero_to_act=hero_to_act,
                        action_labels=action_labels,
                        action_kind="check",
                    )
                )
            self._last_checked[anchor] = seat.checked

            self._prev[anchor] = seat

        return events

    def reset_hand(self, *, seed_blinds: bool = True) -> None:
        self.last_street_key = "preflop:0"
        self._last_street_bet = {}
        self._last_checked = {}
        self._pending_blind_seed = seed_blinds
        for anchor, seat in list(self._prev.items()):
            if seat.folded:
                self._last_folded[anchor] = False

    def _maybe_seed_blind_posts(
        self,
        seats: dict[str, SeatSnapshot],
        *,
        street: str,
        board_count: int,
        pot: float | None,
        hero_to_act: bool,
        action_labels: list[str],
    ) -> list[HandLogEvent]:
        if not self._pending_blind_seed or street != "preflop" or board_count != 0:
            return []
        self._pending_blind_seed = False
        bb = infer_preflop_bb(seats)
        sb = infer_preflop_sb(bb)
        if bb is None:
            return []

        rows: list[tuple[int, int, SeatSnapshot, str, float]] = []
        for anchor, seat in seats.items():
            if not seat.occupied or seat.folded or seat.street_bet is None:
                continue
            kind = blind_post_kind(street_bet=seat.street_bet, bb=bb, sb=sb)
            if kind is None:
                continue
            order = 0 if kind == "post_sb" else 1
            sort_anchor = int(anchor) if anchor.isdigit() else 0
            rows.append((order, sort_anchor, seat, kind, seat.street_bet))

        if not rows:
            self._pending_blind_seed = True
            return []

        rows.sort(key=lambda r: (r[0], r[1]))
        events: list[HandLogEvent] = []
        for _, _, seat, kind, bet in rows:
            self._last_street_bet[seat.anchor] = bet
            events.append(
                _seat_event(
                    "seat_action",
                    seat=seat,
                    street=street,
                    board_count=board_count,
                    pot=pot,
                    hero_to_act=hero_to_act,
                    action_labels=action_labels,
                    action_kind=kind,
                )
            )
        return events

    def _is_stale_carryover_bet(
        self,
        seats: dict[str, SeatSnapshot],
        board_count: int,
        bet: float,
        last_bet: float | None,
    ) -> bool:
        """After a new board street, UI often still shows last street's uniform chips."""
        if board_count < 3 or last_bet is not None:
            return False
        active = [
            s
            for s in seats.values()
            if s.occupied and not s.folded and s.street_bet is not None
        ]
        if len(active) < 2:
            return False
        if not all(abs(s.street_bet - bet) < 0.02 for s in active):
            return False
        if any(s.street_bet is None for s in seats.values() if s.occupied and not s.folded):
            self._stale_uniform_bet = None
            return False
        if self._stale_uniform_bet is None:
            self._stale_uniform_bet = bet
            return True
        return abs(bet - self._stale_uniform_bet) < 0.02

    def reset_roster(self) -> None:
        self._prev.clear()
        self._last_street_bet.clear()
        self._last_folded.clear()
        self._last_checked.clear()
        self.last_acting_anchor = None
        self.last_street_key = "preflop:0"


def _seat_event(
    event: str,
    *,
    seat: SeatSnapshot,
    street: str,
    board_count: int,
    pot: float | None,
    hero_to_act: bool,
    action_labels: list[str],
    action_kind: str | None = None,
) -> HandLogEvent:
    return HandLogEvent(
        event=event,
        street=street,
        board_card_count=board_count,
        pot=pot,
        hero_to_act=hero_to_act,
        action_labels=list(action_labels),
        seat_anchor=seat.anchor,
        seat_name=seat.name,
        seat_stack=seat.stack,
        seat_street_bet=seat.street_bet,
        action_kind=action_kind,
    )