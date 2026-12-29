from __future__ import annotations

from dataclasses import dataclass, field

from src.state.action_log import StreetActionLog
from src.state.hand_boundary import (
    hero_hole_key,
    preflop_pot_reset,
    snap_for_hand_flush,
)
from src.state.hand_state import HandLogEvent, HandSnapshot
from src.state.seat_tracker import SeatRosterTracker
from src.vision.cards import street_from_board_count


def hero_stack_chips(snap: HandSnapshot) -> float | None:
    for s in snap.seats.values():
        if s.is_hero and s.stack is not None:
            return float(s.stack)
    return None


@dataclass
class HandTracker:
    """Stabilizes noisy vision across frames and logs hand progression."""

    seat_roster: SeatRosterTracker = field(default_factory=SeatRosterTracker)
    action_log: StreetActionLog = field(default_factory=StreetActionLog)
    last_street: str = "preflop"
    last_board_count: int = 0
    last_pot: float | None = None
    stable_board_count: int = 0
    stable_board_cards: list[str] = field(default_factory=list)
    stable_pot: float | None = None
    _board_streak: int = 0
    _pot_streak: int = 0
    _pending_board: int | None = None
    _pending_pot: float | None = None
    pot_ledger: float | None = None
    last_hero_street_bet: float | None = None
    last_hero_folded: bool = False
    hero_folded_this_hand: bool = False
    last_opponent_folded: bool = False
    last_hero_checked: bool = False
    last_opponent_checked: bool = False
    hero_checked_this_street: bool = False
    hand_number: int = 0
    _hand_open: bool = False
    _last_dealt_hole_key: tuple[str, ...] | None = None
    _hand_narrative: list[str] = field(default_factory=list)
    preflop_raiser_anchor: str | None = None
    preflop_3bet: bool = False
    _preflop_raise_count: int = 0
    premium_top_set_flop_line: str | None = None
    turn_street_check_through: bool = False
    _flop_had_street_bet: bool = False
    _flop_street_bets_cleared: bool = False
    _flop_baseline_pot: float | None = None
    _turn_had_street_bet: bool = False
    hero_turn_wager_line: str | None = None
    _turn_hero_bet_peak: float = 0.0
    _turn_villain_bet_peak: float = 0.0
    _turn_hero_faced_raise: bool = False
    hero_bb_limped_pot: bool = False
    hero_bb_this_hand: bool = False
    _bb_limped_pot_pending: bool = False
    hand_pnl_stack_open: float | None = None
    hand_pnl_stack_last: float | None = None
    hand_pnl_buy_in_chips: float = 0.0
    hand_pnl_max_pot: float = 0.0
    hand_pnl_street_peak: float = 0.0
    hand_pnl_total_invested: float = 0.0
    hand_pnl_invest_board: int | None = None
    hero_saw_flop: bool = False

    def _hero_invested_chips(self) -> float:
        return self.hand_pnl_total_invested + self.hand_pnl_street_peak

    def hero_hand_profit_chips(
        self, end_stack: float | None, *, bb_size: float | None = None
    ) -> float | None:
        """Stack change this hand minus table buy-ins (not pot winnings)."""
        if self.hand_pnl_stack_open is None or end_stack is None:
            return None
        self._finalize_hand_pnl_investment_board()
        stack_delta = end_stack - self.hand_pnl_stack_open
        invested = self._hero_invested_chips()
        bb = bb_size if bb_size and bb_size > 0.01 else 0.5
        unexplained_up = stack_delta - self.hand_pnl_buy_in_chips
        if unexplained_up > 0.01:
            if self.last_hero_folded and stack_delta > bb and invested < bb:
                self.hand_pnl_buy_in_chips += unexplained_up
            elif (
                self.hand_pnl_max_pot > 0.01
                and stack_delta > self.hand_pnl_max_pot + bb * 0.05
            ):
                excess = stack_delta - self.hand_pnl_max_pot
                self.hand_pnl_buy_in_chips += excess
        profit = stack_delta - self.hand_pnl_buy_in_chips
        loss = -profit
        if (
            profit < -0.01
            and loss > invested + bb
            and self.hand_pnl_max_pot > 0.01
            and loss > self.hand_pnl_max_pot + bb
        ):
            # Stack fell to a new table buy-in; count only chips put in this hand.
            return -invested if invested > 0.01 else 0.0
        return profit

    def _finalize_hand_pnl_investment_board(self) -> None:
        if self.hand_pnl_invest_board is None:
            return
        self.hand_pnl_total_invested += self.hand_pnl_street_peak
        self.hand_pnl_street_peak = 0.0
        self.hand_pnl_invest_board = None

    def _track_hero_hand_pnl_pot(self, pot: float | None) -> None:
        if not self._hand_open or pot is None:
            return
        if pot > self.hand_pnl_max_pot:
            self.hand_pnl_max_pot = pot

    def _track_hero_hand_pnl_investment(
        self, *, board_count: int, hero_street_bet: float | None
    ) -> None:
        if not self._hand_open:
            return
        if self.hand_pnl_invest_board is None:
            self.hand_pnl_invest_board = board_count
        elif board_count != self.hand_pnl_invest_board:
            self.hand_pnl_total_invested += self.hand_pnl_street_peak
            self.hand_pnl_street_peak = 0.0
            self.hand_pnl_invest_board = board_count
        if hero_street_bet is not None and hero_street_bet > self.hand_pnl_street_peak:
            self.hand_pnl_street_peak = hero_street_bet

    def note_top_up(self, stack_before: float, stack_after: float) -> float:
        """Exclude rebuy chips from hand P&L (not a win or loss)."""
        added = max(0.0, float(stack_after) - float(stack_before))
        if added < 0.01:
            return 0.0
        self.hand_pnl_buy_in_chips += added
        # After leave/reseat, stack open was still the old posted stack — anchor
        # to pre-rebuy chips so end - open - buy_in ≈ 0 for the rebuy frame.
        if self.hand_pnl_stack_open is not None:
            self.hand_pnl_stack_open = float(stack_before)
        if self.hand_pnl_stack_last is not None:
            self.hand_pnl_stack_last = float(stack_after)
        return added

    def _track_hero_hand_pnl_stack(self, raw: HandSnapshot) -> None:
        if not self._hand_open:
            return
        stack = hero_stack_chips(raw)
        if stack is None:
            return
        if self.hand_pnl_stack_open is None:
            self.hand_pnl_stack_open = stack
            self.hand_pnl_stack_last = stack
            return
        delta = stack - self.hand_pnl_stack_last
        if delta > 0.01 and self.last_hero_folded:
            self.hand_pnl_buy_in_chips += delta
        self.hand_pnl_stack_last = stack

    def note_premium_top_set_flop_action(self, *, reason: str, street: str) -> None:
        if street != "flop":
            return
        if reason.startswith("premium_top_set_flop_call"):
            self.premium_top_set_flop_line = "called"
        elif reason.startswith("premium_top_set_flop_check"):
            self.premium_top_set_flop_line = "check_check"
        elif "bet" in reason or "raise" in reason:
            self._flop_had_street_bet = True
            if self.premium_top_set_flop_line is None:
                self.premium_top_set_flop_line = "bet"

    def update(self, raw: HandSnapshot) -> tuple[HandSnapshot, list[HandLogEvent]]:
        events: list[HandLogEvent] = []

        board_count = self._stabilize_int(
            raw.board_card_count,
            pending_attr="_pending_board",
            streak_attr="_board_streak",
            stable_attr="stable_board_count",
        )
        pot_dom = self._stabilize_float(
            raw.pot,
            pending_attr="_pending_pot",
            streak_attr="_pot_streak",
            stable_attr="stable_pot",
        )
        pot = self._ledger_pot(pot_dom, board_count=board_count)

        street = street_from_board_count(board_count)
        board_cards = self._stabilize_board_cards(board_count, raw.board_cards)
        hero_hole_cards = list(raw.hero_hole_cards)
        opponent_hole_cards = list(raw.opponent_hole_cards)

        events.extend(
            self._sync_hand_lifecycle(
                raw=raw,
                street=street,
                board_count=board_count,
                pot=pot,
                board_cards=board_cards,
                hero_hole_cards=hero_hole_cards,
            )
        )

        board_count = self.stable_board_count
        street = street_from_board_count(board_count)
        board_cards = self._stabilize_board_cards(board_count, raw.board_cards)
        pot = self._ledger_pot(pot_dom, board_count=board_count)

        if raw.hero_folded:
            self.hero_folded_this_hand = True
        if (
            self._hand_open
            and board_count >= 3
            and not raw.hero_folded
            and not self.hero_folded_this_hand
        ):
            self.hero_saw_flop = True

        if board_count != self.last_board_count:
            if self.last_board_count < 3 <= board_count:
                if self._bb_limped_pot_pending:
                    self.hero_bb_limped_pot = True
                    self.hero_bb_this_hand = True
                self._bb_limped_pot_pending = False
                self._flop_street_bets_cleared = False
                self._flop_baseline_pot = pot
            if self.last_board_count == 3 and board_count == 4:
                if self.premium_top_set_flop_line is None:
                    self.premium_top_set_flop_line = (
                        "bet" if self._flop_had_street_bet else "check_check"
                    )
                self._turn_had_street_bet = False
                self.turn_street_check_through = False
                self.hero_turn_wager_line = None
                self._turn_hero_bet_peak = 0.0
                self._turn_villain_bet_peak = 0.0
                self._turn_hero_faced_raise = False
            if self.last_board_count == 4 and board_count == 5:
                self.turn_street_check_through = not self._turn_had_street_bet
                self.hero_turn_wager_line = self._classify_hero_turn_wager_line()
            self.last_hero_checked = False
            self.last_opponent_checked = False
            self.hero_checked_this_street = False
            events.append(
                HandLogEvent(
                    event="board_cards_changed",
                    street=street,
                    board_card_count=board_count,
                    pot=pot,
                    hero_to_act=raw.hero_to_act,
                    action_labels=list(raw.action_labels),
                    board_cards=board_cards,
                    hero_hole_cards=hero_hole_cards,
                )
            )
        elif street != self.last_street:
            self.hero_checked_this_street = False
            events.append(
                HandLogEvent(
                    event="street_changed",
                    street=street,
                    board_card_count=board_count,
                    pot=pot,
                    hero_to_act=raw.hero_to_act,
                    action_labels=list(raw.action_labels),
                )
            )

        if pot is not None and self.last_pot is not None:
            if abs(pot - self.last_pot) >= max(1.0, self.last_pot * 0.05):
                events.append(
                    HandLogEvent(
                        event="pot_changed",
                        street=street,
                        board_card_count=board_count,
                        pot=pot,
                        hero_to_act=raw.hero_to_act,
                        action_labels=list(raw.action_labels),
                    )
                )
        elif pot is not None and self.last_pot is None:
            events.append(
                HandLogEvent(
                    event="pot_seen",
                    street=street,
                    board_card_count=board_count,
                    pot=pot,
                    hero_to_act=raw.hero_to_act,
                    action_labels=list(raw.action_labels),
                )
            )

        self.last_street = street
        self.last_board_count = board_count
        self.last_pot = pot

        hero_bet = raw.hero_street_bet
        if hero_bet is not None and (
            self.last_hero_street_bet is None
            or abs(hero_bet - self.last_hero_street_bet) >= 0.01
        ):
            events.append(
                HandLogEvent(
                    event="hero_street_bet_changed",
                    street=street,
                    board_card_count=board_count,
                    pot=pot,
                    hero_to_act=raw.hero_to_act,
                    action_labels=list(raw.action_labels),
                )
            )
            self.last_hero_street_bet = hero_bet

        if raw.hero_folded and not self.last_hero_folded:
            events.append(
                HandLogEvent(
                    event="hero_folded",
                    street=street,
                    board_card_count=board_count,
                    pot=pot,
                    hero_to_act=raw.hero_to_act,
                    action_labels=list(raw.action_labels),
                )
            )
        heads_up = raw.occupied_seat_count < 3
        if (
            heads_up
            and raw.opponent_folded
            and not self.last_opponent_folded
        ):
            events.append(
                HandLogEvent(
                    event="opponent_folded",
                    street=street,
                    board_card_count=board_count,
                    pot=pot,
                    hero_to_act=raw.hero_to_act,
                    action_labels=list(raw.action_labels),
                )
            )
        self.last_hero_folded = raw.hero_folded
        self.last_opponent_folded = raw.opponent_folded
        self._track_hero_hand_pnl_pot(pot)
        self._track_hero_hand_pnl_investment(
            board_count=board_count,
            hero_street_bet=hero_bet,
        )
        self._track_hero_hand_pnl_stack(raw)

        if street == "flop":
            occupied_bets = [
                (s.street_bet or 0.0) for s in raw.seats.values() if s.occupied
            ]
            flop_peak = max(occupied_bets) if occupied_bets else 0.0
            if flop_peak <= 0.05:
                self._flop_street_bets_cleared = True
                if pot is not None:
                    self._flop_baseline_pot = pot
            leftover_preflop_bets = (
                flop_peak > 0.05 and not self._flop_street_bets_cleared
            )
            pot_increased = (
                pot is not None
                and self._flop_baseline_pot is not None
                and pot > self._flop_baseline_pot + 0.05
            )
            if flop_peak > 0.05 and (not leftover_preflop_bets or pot_increased):
                self._flop_had_street_bet = True
                if self.premium_top_set_flop_line is None:
                    self.premium_top_set_flop_line = "bet"

        if street == "turn":
            occupied_bets = [
                (s.street_bet or 0.0) for s in raw.seats.values() if s.occupied
            ]
            turn_peak = max(occupied_bets) if occupied_bets else 0.0
            if turn_peak > 0.05:
                self._turn_had_street_bet = True
            hero_peak = hero_bet or 0.0
            villain_peak = 0.0
            for s in raw.seats.values():
                if s.is_hero or not s.occupied:
                    continue
                villain_peak = max(villain_peak, s.street_bet or 0.0)
            self._turn_hero_bet_peak = max(self._turn_hero_bet_peak, hero_peak)
            self._turn_villain_bet_peak = max(self._turn_villain_bet_peak, villain_peak)
            if (
                self._turn_hero_bet_peak > 0.05
                and villain_peak > self._turn_hero_bet_peak + 0.05
            ):
                self._turn_hero_faced_raise = True

        if raw.hero_checked:
            self.hero_checked_this_street = True
        if raw.hero_checked and not self.last_hero_checked:
            events.append(
                HandLogEvent(
                    event="hero_checked",
                    street=street,
                    board_card_count=board_count,
                    pot=pot,
                    hero_to_act=raw.hero_to_act,
                    action_labels=list(raw.action_labels),
                )
            )
        if (
            heads_up
            and raw.opponent_checked
            and not self.last_opponent_checked
        ):
            events.append(
                HandLogEvent(
                    event="opponent_checked",
                    street=street,
                    board_card_count=board_count,
                    pot=pot,
                    hero_to_act=raw.hero_to_act,
                    action_labels=list(raw.action_labels),
                )
            )
        self.last_hero_checked = raw.hero_checked
        self.last_opponent_checked = raw.opponent_checked

        if raw.seats:
            seat_events = self.seat_roster.update(
                raw.seats,
                street=street,
                board_count=board_count,
                pot=pot,
                hero_to_act=raw.hero_to_act,
                action_labels=list(raw.action_labels),
            )
            events.extend(seat_events)
            self._update_preflop_raiser(seat_events, street=street)
            self._latch_preflop_3bet_from_tiers(raw, street=street)

        if street == "preflop":
            from src.poker.position_8max import (
                TableLayout8,
                hero_is_big_blind_preflop,
                infer_button_from_blinds,
            )

            btn = infer_button_from_blinds(raw)
            layout = TableLayout8(button_anchor=btn) if btn is not None else None
            if hero_is_big_blind_preflop(raw, layout):
                self.hero_bb_this_hand = True
            self._refresh_bb_limped_pending(raw)
        stable = HandSnapshot(
            street=street,
            board_card_count=board_count,
            pot=pot,
            pot_displayed=raw.pot_displayed,
            pot_raw=pot_dom,
            to_call=raw.to_call,
            opponent_bet=raw.opponent_bet,
            hero_to_act=raw.hero_to_act,
            action_labels=list(raw.action_labels),
            check_call_mode=raw.check_call_mode,
            bet_preset_count=raw.bet_preset_count,
            bet_presets=list(raw.bet_presets),
            bet_preset_amounts=list(raw.bet_preset_amounts),
            hero_street_bet=hero_bet,
            hero_folded=raw.hero_folded,
            opponent_folded=raw.opponent_folded,
            hero_checked=raw.hero_checked,
            opponent_checked=raw.opponent_checked,
            hero_checked_this_street=self.hero_checked_this_street or raw.hero_checked,
            board_cards=board_cards,
            hero_hole_cards=hero_hole_cards,
            opponent_hole_cards=opponent_hole_cards,
            seats=dict(raw.seats),
            occupied_seat_count=raw.occupied_seat_count,
            acting_seat_anchor=raw.acting_seat_anchor,
            preflop_raiser_anchor=self.preflop_raiser_anchor,
            preflop_3bet=self.preflop_3bet,
            premium_top_set_flop_line=self.premium_top_set_flop_line,
            turn_street_check_through=self.turn_street_check_through,
            hero_turn_wager_line=self.hero_turn_wager_line,
            hero_bb_limped_pot=self.hero_bb_limped_pot,
            hero_saw_flop=self.hero_saw_flop,
            hero_defended_as_bb=self.hero_bb_this_hand or self.hero_bb_limped_pot,
            showdown_payout_visible=raw.showdown_payout_visible,
            showdown_winner_anchor=raw.showdown_winner_anchor,
            showdown_pot_award=raw.showdown_pot_award,
            confidence=dict(raw.confidence),
        )
        log_events = self.action_log.ingest(stable, events)
        events.extend(log_events)
        for ev in log_events:
            if ev.event == "street_action_complete" and ev.action_line:
                self._append_hand_narrative(ev)
        return stable, events

    def _refresh_bb_limped_pending(self, snap: HandSnapshot) -> None:
        from src.poker.position_8max import (
            TableLayout8,
            hero_is_big_blind_preflop,
            infer_bb_size,
            infer_button_from_blinds,
            villain_limped_to_bb,
            voluntary_raise_present,
        )

        bb = infer_bb_size(snap)
        if bb <= 0:
            return
        btn = infer_button_from_blinds(snap)
        layout = TableLayout8(button_anchor=btn) if btn is not None else None
        pos = "BB" if hero_is_big_blind_preflop(snap, layout) else None
        if pos != "BB":
            self._bb_limped_pot_pending = False
            return
        if voluntary_raise_present(snap, bb_size=bb):
            self._bb_limped_pot_pending = False
            return
        if villain_limped_to_bb(snap, bb_size=bb):
            self._bb_limped_pot_pending = True
        else:
            self._bb_limped_pot_pending = False

    def _update_preflop_raiser(
        self, events: list[HandLogEvent], *, street: str
    ) -> None:
        if street != "preflop":
            return
        for ev in events:
            if ev.event != "seat_action" or not ev.seat_anchor:
                continue
            kind = (ev.action_kind or "").lower()
            if kind == "raise":
                self.preflop_raiser_anchor = ev.seat_anchor
            elif kind == "bet":
                self.preflop_raiser_anchor = ev.seat_anchor
            if kind in ("raise", "bet"):
                self._preflop_raise_count += 1
                if self._preflop_raise_count >= 2:
                    self.preflop_3bet = True

    def _latch_preflop_3bet_from_tiers(self, snap: HandSnapshot, *, street: str) -> None:
        if street != "preflop" or self.preflop_3bet:
            return
        from src.poker.position_8max import infer_bb_size, preflop_raise_tiers

        bb = infer_bb_size(snap) or 1.0
        if len(preflop_raise_tiers(snap, bb_size=bb, include_folded=True)) >= 2:
            self.preflop_3bet = True

    def _append_hand_narrative(self, ev: HandLogEvent) -> None:
        if not self._hand_open:
            return
        block = ev.action_line.strip()
        if ev.pot is not None:
            block = f"{block}\n→ pot {ev.pot:g}"
        self._hand_narrative.append(block)

    def _stabilize_board_cards(
        self, board_count: int, raw_cards: list[str]
    ) -> list[str]:
        if board_count == 0:
            self.stable_board_cards = []
            return []
        cards = list(raw_cards)
        if len(cards) == board_count:
            self.stable_board_cards = cards
            return cards
        if len(self.stable_board_cards) == board_count:
            return list(self.stable_board_cards)
        return cards

    def _ledger_pot(self, dom_pot: float | None, *, board_count: int) -> float | None:
        """Hand pot — only grows until a new hand (site center pot often flickers down)."""
        if dom_pot is None:
            return self.pot_ledger
        if board_count == 0 and self.last_board_count > 0:
            self.pot_ledger = dom_pot
            return dom_pot
        if preflop_pot_reset(
            board_count=board_count, dom_pot=dom_pot, pot_ledger=self.pot_ledger
        ):
            self.pot_ledger = dom_pot
            return dom_pot
        if self.pot_ledger is None:
            self.pot_ledger = dom_pot
            return dom_pot
        if dom_pot >= self.pot_ledger - 0.01:
            self.pot_ledger = dom_pot
            return dom_pot
        return self.pot_ledger

    def _stabilize_int(
        self,
        value: int,
        *,
        pending_attr: str,
        streak_attr: str,
        stable_attr: str,
    ) -> int:
        pending = getattr(self, pending_attr)
        streak = getattr(self, streak_attr)
        stable = getattr(self, stable_attr)

        if value == pending:
            streak += 1
        else:
            pending = value
            streak = 1

        if streak >= 2:
            # Board: hold flop+ through brief partial 1–2 card reads, not a cleared board.
            if (
                stable_attr == "stable_board_count"
                and stable >= 3
                and pending is not None
                and 0 < pending < 3
                and streak < 5
            ):
                return stable
            stable = pending if pending is not None else stable

        setattr(self, pending_attr, pending)
        setattr(self, streak_attr, streak)
        setattr(self, stable_attr, stable)
        return stable

    def _stabilize_float(
        self,
        value: float | None,
        *,
        pending_attr: str,
        streak_attr: str,
        stable_attr: str,
    ) -> float | None:
        pending = getattr(self, pending_attr)
        streak = getattr(self, streak_attr)
        stable = getattr(self, stable_attr)

        if value is None:
            return stable

        if pending is not None and abs(value - pending) < 0.01:
            streak += 1
        else:
            pending = value
            streak = 1

        if streak >= 2:
            stable = pending

        setattr(self, pending_attr, pending)
        setattr(self, streak_attr, streak)
        setattr(self, stable_attr, stable)
        return stable

    def _sync_hand_lifecycle(
        self,
        *,
        raw: HandSnapshot,
        street: str,
        board_count: int,
        pot: float | None,
        board_cards: list[str],
        hero_hole_cards: list[str],
    ) -> list[HandLogEvent]:
        out: list[HandLogEvent] = []
        hole_key = hero_hole_key(hero_hole_cards)
        joined_mid = raw.board_card_count > 0 or len(raw.board_cards) > 0

        if (
            self.stable_board_count == 0
            and self.last_board_count >= 3
            and self._hand_open
        ):
            out.extend(
                self._close_hand(
                    raw=raw,
                    street=street,
                    board_count=board_count,
                    pot=pot,
                    board_cards=board_cards,
                    hero_hole_cards=hero_hole_cards,
                )
            )
        elif (
            self.stable_board_count == 0
            and board_count == 0
            and self.last_board_count > 0
            and self.hero_saw_flop
        ):
            out.extend(
                self._close_hand(
                    raw=raw,
                    street=street,
                    board_count=board_count,
                    pot=pot,
                    board_cards=board_cards,
                    hero_hole_cards=hero_hole_cards,
                )
            )

        if hole_key and hole_key != self._last_dealt_hole_key:
            if self._hand_open:
                out.extend(
                    self._close_hand(
                        raw=raw,
                        street=street,
                        board_count=board_count,
                        pot=pot,
                        board_cards=board_cards,
                        hero_hole_cards=hero_hole_cards,
                    )
                )
            out.extend(
                self._open_hand(
                    hole_key=hole_key,
                    hero_hole_cards=hero_hole_cards,
                    street=street,
                    board_count=board_count,
                    pot=pot,
                    hero_to_act=raw.hero_to_act,
                    action_labels=list(raw.action_labels),
                    dom_pot=raw.pot,
                    joined_mid_hand=joined_mid,
                )
            )

        return out

    def _close_hand(
        self,
        *,
        raw: HandSnapshot,
        street: str,
        board_count: int,
        pot: float | None,
        board_cards: list[str],
        hero_hole_cards: list[str],
    ) -> list[HandLogEvent]:
        if not self._hand_open:
            return []
        self._finalize_hand_pnl_investment_board()
        pnl_hero_saw_flop = self.hero_saw_flop
        pnl_stack_open = self.hand_pnl_stack_open
        pnl_buy_in_excluded = self.hand_pnl_buy_in_chips
        pnl_max_pot = self.hand_pnl_max_pot
        pnl_invested = self._hero_invested_chips()
        snap = snap_for_hand_flush(
            street=street,
            board_count=board_count,
            pot=pot,
            hero_to_act=raw.hero_to_act,
            action_labels=list(raw.action_labels),
            board_cards=board_cards,
            hero_hole_cards=hero_hole_cards,
            raw=raw,
        )
        out: list[HandLogEvent] = list(self.action_log.flush_hand_end(snap))
        hero_line = " ".join(hero_hole_cards) if hero_hole_cards else ""
        history_parts = []
        if hero_line:
            history_parts.append(f"Hero: {hero_line}")
        if board_cards:
            history_parts.append(f"Board: {' '.join(board_cards)}")
        history_parts.extend(self._hand_narrative)
        hand_history = "\n\n".join(history_parts) if history_parts else None
        out.append(
            HandLogEvent(
                event="hand_end",
                street=street,
                board_card_count=board_count,
                pot=pot,
                hero_to_act=raw.hero_to_act,
                action_labels=list(raw.action_labels),
                board_cards=board_cards,
                hero_hole_cards=hero_hole_cards,
                hand_number=self.hand_number,
                action_line=hand_history,
                pnl_hero_saw_flop=pnl_hero_saw_flop,
                pnl_stack_open=pnl_stack_open,
                pnl_buy_in_excluded_chips=pnl_buy_in_excluded,
                pnl_max_pot=pnl_max_pot,
                pnl_hero_invested_chips=pnl_invested,
            )
        )
        self._reset_hand_trackers()
        self._hand_open = False
        return out

    def _open_hand(
        self,
        *,
        hole_key: tuple[str, ...],
        hero_hole_cards: list[str],
        street: str,
        board_count: int,
        pot: float | None,
        hero_to_act: bool,
        action_labels: list[str],
        dom_pot: float | None = None,
        joined_mid_hand: bool = False,
    ) -> list[HandLogEvent]:
        self.hand_number += 1
        self._hand_open = True
        self._last_dealt_hole_key = hole_key
        self._hand_narrative = []
        self._reset_hand_trackers(seed_blinds=not joined_mid_hand)
        if not joined_mid_hand:
            self.stable_board_count = 0
            self.stable_board_cards = []
            self._pending_board = 0
            self._board_streak = 2
            board_count = 0
            street = street_from_board_count(0)
        fresh_pot = dom_pot if dom_pot is not None else pot
        if fresh_pot is not None:
            self.pot_ledger = fresh_pot
            self.stable_pot = fresh_pot
            self.last_pot = fresh_pot
        start_note = (
            "(joined mid-hand — streets before watch are not in this log)"
            if joined_mid_hand
            else None
        )
        return [
            HandLogEvent(
                event="hand_start",
                street=street,
                board_card_count=board_count,
                pot=pot,
                hero_to_act=hero_to_act,
                action_labels=action_labels,
                hero_hole_cards=hero_hole_cards,
                hand_number=self.hand_number,
                action_line=start_note,
            )
        ]

    def _classify_hero_turn_wager_line(self) -> str:
        if self._turn_hero_bet_peak > 0.05 and self._turn_hero_faced_raise:
            return "bet_raised_called"
        if self._turn_hero_bet_peak > 0.05:
            return "bet_called"
        if self._turn_villain_bet_peak > 0.05:
            return "called"
        return "check"

    def _reset_hand_trackers(self, *, seed_blinds: bool = False) -> None:
        self.preflop_raiser_anchor = None
        self.preflop_3bet = False
        self._preflop_raise_count = 0
        self.premium_top_set_flop_line = None
        self.turn_street_check_through = False
        self._flop_had_street_bet = False
        self._flop_street_bets_cleared = False
        self._flop_baseline_pot = None
        self._turn_had_street_bet = False
        self.hero_turn_wager_line = None
        self._turn_hero_bet_peak = 0.0
        self._turn_villain_bet_peak = 0.0
        self._turn_hero_faced_raise = False
        self.hero_bb_limped_pot = False
        self.hero_bb_this_hand = False
        self._bb_limped_pot_pending = False
        self.last_hero_folded = False
        self.hero_folded_this_hand = False
        self.last_opponent_folded = False
        self.last_hero_checked = False
        self.last_opponent_checked = False
        self.hero_checked_this_street = False
        self.last_hero_street_bet = None
        self.hand_pnl_stack_open = None
        self.hand_pnl_stack_last = None
        self.hand_pnl_buy_in_chips = 0.0
        self.hand_pnl_max_pot = 0.0
        self.hand_pnl_street_peak = 0.0
        self.hand_pnl_total_invested = 0.0
        self.hand_pnl_invest_board = None
        self.hero_saw_flop = False
        self.seat_roster.reset_hand(seed_blinds=seed_blinds)
        self.action_log.reset_hand()

    def reset_hand(self) -> None:
        self.last_street = "preflop"
        self.last_board_count = 0
        self.last_pot = None
        self.stable_board_count = 0
        self.stable_board_cards = []
        self.stable_pot = None
        self._board_streak = 0
        self._pot_streak = 0
        self._pending_board = None
        self._pending_pot = None
        self.pot_ledger = None
        self.last_hero_street_bet = None
        self.last_hero_folded = False
        self.hero_folded_this_hand = False
        self.last_opponent_folded = False
        self.last_hero_checked = False
        self.last_opponent_checked = False
        self.hero_checked_this_street = False
        self.hand_number = 0
        self._hand_open = False
        self._last_dealt_hole_key = None
        self.seat_roster.reset_roster()
        self.action_log.reset_hand()