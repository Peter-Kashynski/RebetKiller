"""Leave and re-buy when stack falls below a fraction of table buy-in."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from src.actuation.dom_clicker import (
    click_empty_seat,
    click_exit_game,
    click_im_back,
    click_leave_game_confirm,
    click_leave_seat,
    click_take_seat,
    exit_game_visible,
    im_back_visible,
    leave_seat_visible,
    read_intended_stack_max_buy_in,
    set_intended_stack_to_max,
    take_seat_visible,
)
from src.actuation.table_caps import TableCapStore, table_key_from_url
from src.config import ROOT
from src.dom.rebet_reader import DomConfig, RebetDomReader
from src.state.hand_state import HandSnapshot

_PAUSE_AUTO_RESEAT_FLAG = ROOT / "runs" / "pause_auto_reseat.flag"


def auto_reseat_paused() -> bool:
    """When set (see tools/pause_auto_reseat.ps1), never click empty seats / TAKE THE SEAT."""
    return _PAUSE_AUTO_RESEAT_FLAG.is_file()

STEP_TIMEOUT_S = 45.0
POLL_GAP_S = 0.35
PICK_SEAT_POLL_S = 0.12
# A seat can be sniped between the empty-seat click and TAKE THE SEAT.
TAKE_SEAT_MAX_TRIES = 3
POST_TOP_UP_COOLDOWN_S = 12.0
# After leaving a short table, avoid immediate pick_seat (leave/rejoin loops).
SHORT_TABLE_REJOIN_COOLDOWN_S = 30.0
# After LEAVE SEAT on a short table, wait before Exit Game. Do not rejoin.
SHORT_TABLE_EXIT_WAIT_S = 10.0
# Play one more hand after the table goes short before leaving.
SHORT_TABLE_ONE_MORE_HAND_MAX_S = 90.0
# Exit Game is often missing for a beat after LEAVE SEAT: retry, do not assume success.
EXIT_RETRY_GAP_S = 1.5
EXIT_MAX_TRIES = 8
# Don't spam I'm Back while the sit-out button is still on screen.
IM_BACK_CLICK_GAP_S = 1.5
# Ignore brief seated/unseated DOM flicker so the buy-in line is not reprinted.
UNSEATED_BUYIN_CLEAR_S = 2.5
# ReBet cash tables use these max buy-ins. Winners may sit a bit above the cap.
STANDARD_TABLE_BUY_INS = (25.0, 50.0, 100.0, 150.0, 200.0)
_WINNER_OVER_MAX = 1.20
# A 100-max winner can sit well above 100; do not treat that as a 150-max table.
_CONFIG_WINNER_CAP = 2.0


def infer_table_buy_in_from_stacks(
    stacks: list[float],
    *,
    fallback: float,
) -> float | None:
    """Guess table max buy-in from seated stacks when the sit dialog was never seen."""
    vals = [float(s) for s in stacks if s is not None and float(s) >= 5.0]
    if not vals:
        return None
    peak = max(vals)

    matched = [
        standard
        for standard in STANDARD_TABLE_BUY_INS
        if peak <= standard * 2.5 + 0.05
        and any(abs(v - standard) <= max(1.5, standard * 0.03) for v in vals)
    ]
    if matched:
        best = max(matched)
        if fallback > 0 and best > fallback + 0.05:
            fallback_tol = max(1.5, fallback * 0.03)
            fallback_seen = any(abs(v - fallback) <= fallback_tol for v in vals)
            winner_cap = fallback * _CONFIG_WINNER_CAP
            # 25-max winners often sit near 50. If players are still stacked at
            # the configured max, that 50-chip stack is a winner, not a 50 table.
            if fallback_seen:
                winner_cap = max(winner_cap, fallback * 2.0 * _WINNER_OVER_MAX)
            if peak <= winner_cap + 0.05:
                at_or_below = [m for m in matched if m <= fallback + 0.05]
                return max(at_or_below) if at_or_below else fallback
        return best

    holding: float | None = None
    for standard in STANDARD_TABLE_BUY_INS:
        if peak <= standard * _WINNER_OVER_MAX + 0.05:
            holding = standard
            break
    if holding is None:
        return None

    if fallback > 0 and peak <= fallback * _WINNER_OVER_MAX + 0.05:
        if holding + 0.05 < fallback and peak >= holding * 0.75:
            return holding
        return fallback

    if fallback > 0 and peak > fallback * 1.05 + 0.05:
        # Deep stacks on the configured table are winners, not a larger max buy-in.
        if peak <= fallback * _CONFIG_WINNER_CAP + 0.05:
            return fallback
        # Only jump up when the peak looks like that larger table, not a short 50-chip winner.
        if peak >= holding * 0.80:
            return holding
        return fallback
    if peak >= holding * 0.80:
        return holding
    return fallback if fallback > 0 else None


def _occupied_stacks(snap: HandSnapshot) -> list[float]:
    stacks: list[float] = []
    for seat in snap.seats.values():
        if seat.occupied and seat.stack is not None:
            stacks.append(float(seat.stack))
    return stacks


def _confirmed_hero_seat(snap: HandSnapshot):
    """Hero seat from DOM (You) discovery — name field strips '(You)' so use is_hero."""
    for seat in snap.seats.values():
        if seat.is_hero:
            return seat
    return None


@dataclass(frozen=True)
class TopUpResult:
    stack_before: float
    stack_after: float
    seat_anchor: str | None = None
    buy_in_chips: float | None = None
    reseat: bool = False

    def console_line(self) -> str:
        if self.reseat and self.seat_anchor:
            buy = (
                f"{self.buy_in_chips:.0f}"
                if self.buy_in_chips is not None
                else "max"
            )
            return (
                f"★ Top-up: reseated seat {self.seat_anchor} @ {buy} chips "
                f"({self.stack_before:.2f} → {self.stack_after:.2f})"
            )
        return f"★ Top-up: {self.stack_before:.2f} → {self.stack_after:.2f}"


@dataclass(frozen=True)
class TopUpConfig:
    enabled: bool = True
    buy_in_chips: float = 100.0
    threshold: float = 0.9
    test_mode: bool = False
    # If True, sitting out at idle triggers pick_seat (old behavior). Default False so manual LEAVE SEAT sticks.
    auto_reseat_when_unseated: bool = False
    # Leave when seated count is min or fewer (4 = leave at 4-handed, stay at 5+).
    min_players_at_table: int = 0


def top_up_config_from_dom(dom: DomConfig) -> TopUpConfig:
    return TopUpConfig(
        enabled=dom.top_up_enabled,
        buy_in_chips=dom.top_up_buy_in_chips,
        threshold=dom.top_up_threshold,
        auto_reseat_when_unseated=dom.top_up_auto_reseat_when_unseated,
        min_players_at_table=dom.min_players_at_table,
    )


def format_dollars(amount: float) -> str:
    value = float(amount)
    if abs(value - round(value)) < 0.005:
        return f"${value:.0f}"
    return f"${value:.2f}"


def top_up_status_line(
    *,
    buy_in: float,
    threshold: float,
    min_players: int = 0,
    enabled: bool = True,
) -> str:
    bits: list[str] = []
    if enabled and buy_in > 0:
        bits.append(
            f"max buy-in {format_dollars(buy_in)} · "
            f"top-up < {format_dollars(buy_in * threshold)} ({threshold:.0%})"
        )
    elif not enabled:
        bits.append("no top-up")
    if min_players > 0:
        bits.append(f"leave ≤ {min_players}")
    return " · ".join(bits)


def _occupied_seat_count(snap: HandSnapshot) -> int:
    n = snap.occupied_seat_count
    if n > 0:
        return n
    return sum(1 for s in snap.seats.values() if s.occupied)


def table_has_min_players(
    snap: HandSnapshot,
    min_players: int,
    *,
    hero_seated: bool,
    occupied_count: int | None = None,
) -> bool:
    """Stay only when more than min_players are seated, including hero."""
    if min_players <= 0:
        return True
    n = _occupied_seat_count(snap) if occupied_count is None else occupied_count
    if hero_seated:
        return n > min_players
    return n >= min_players


def _hero_stack(
    snap: HandSnapshot,
    prefer_anchor: str | None = None,
    *,
    anchor_fallback: bool = False,
) -> float | None:
    hero = _confirmed_hero_seat(snap)
    if hero is not None and hero.stack is not None:
        return float(hero.stack)
    if anchor_fallback and prefer_anchor:
        seat = snap.seats.get(prefer_anchor)
        if seat is not None and seat.occupied and seat.stack is not None:
            return float(seat.stack)
    return None


def _hero_seated(
    snap: HandSnapshot,
    prefer_anchor: str | None = None,
    *,
    anchor_fallback: bool = False,
) -> bool:
    hero = _confirmed_hero_seat(snap)
    if hero is not None:
        return hero.occupied
    if anchor_fallback and prefer_anchor:
        seat = snap.seats.get(prefer_anchor)
        return bool(seat is not None and seat.occupied)
    return False


def _hero_effectively_seated(
    snap: HandSnapshot,
    reader: RebetDomReader,
    prefer_anchor: str | None = None,
) -> bool:
    """Snapshot + LEAVE SEAT / I'm Back — sitting out still counts as seated."""
    if _hero_seated(snap, prefer_anchor, anchor_fallback=True):
        return True
    if leave_seat_visible(reader):
        return True
    hero = _confirmed_hero_seat(snap)
    if hero is not None and hero.away:
        return True
    return im_back_visible(reader)


def _hero_anchor(snap: HandSnapshot) -> str | None:
    hero = _confirmed_hero_seat(snap)
    if hero is not None:
        return hero.anchor
    return None


def _hero_in_active_hand(snap: HandSnapshot) -> bool:
    """Dealt in and not folded — finish the hand before LEAVE SEAT."""
    if snap.hero_folded:
        return False
    return len(snap.hero_hole_cards) >= 2


def _table_hand_in_progress(snap: HandSnapshot) -> bool:
    """True until the current hand is fully over, including after hero folds."""
    if snap.hero_to_act:
        return True
    if snap.showdown_payout_visible:
        return True
    if snap.board_card_count > 0 or snap.board_cards:
        return True
    if snap.street in ("flop", "turn", "river"):
        return True
    if len(snap.hero_hole_cards) >= 2:
        return True
    if snap.acting_seat_anchor:
        return True
    for seat in snap.seats.values():
        if not seat.occupied:
            continue
        if seat.acting:
            return True
        if seat.hole_cards and len(seat.hole_cards) >= 2:
            return True
    return False


def stack_below_top_up_threshold(
    stack: float,
    cfg: TopUpConfig,
    *,
    buy_in_chips: float,
) -> bool:
    if buy_in_chips <= 0:
        return False
    floor = buy_in_chips * cfg.threshold - 0.05
    return stack < floor


def needs_top_up(
    snap: HandSnapshot,
    cfg: TopUpConfig,
    *,
    buy_in_chips: float | None = None,
) -> bool:
    stack = _hero_stack(snap)
    if stack is None:
        return False
    buy_in = buy_in_chips if buy_in_chips is not None else cfg.buy_in_chips
    if buy_in <= 0:
        return False
    return stack_below_top_up_threshold(stack, cfg, buy_in_chips=buy_in)


def _log(msg: str, *, quiet: bool) -> None:
    if not quiet:
        print(msg)


def _step_log(msg: str, *, log_quiet: bool, test_mode: bool) -> None:
    """Progress lines only in top-up test harness; one summary line on completion."""
    _log(msg, quiet=log_quiet or not test_mode)


@dataclass
class TopUpRunner:
    cfg: TopUpConfig
    phase: str = "idle"
    prefer_anchor: str | None = None
    started_at: float = 0.0
    step_at: float = 0.0
    _clicked_leave: bool = field(default=False, repr=False)
    _clicked_exit: bool = field(default=False, repr=False)
    _clicked_take: bool = field(default=False, repr=False)
    _set_stack_max: bool = field(default=False, repr=False)
    _active_buy_in: float | None = field(default=None, repr=False)
    _cooldown_until: float = field(default=0.0, repr=False)
    _stack_before: float | None = field(default=None, repr=False)
    _pending_result: TopUpResult | None = field(default=None, repr=False)
    _reseat_flow: bool = field(default=False, repr=False)
    _picked_seat: str | None = field(default=None, repr=False)
    _intended_buy_in: float | None = field(default=None, repr=False)
    _leave_for_short_table: bool = field(default=False, repr=False)
    _exit_wait_until: float = field(default=0.0, repr=False)
    _short_table_join: bool = field(default=False, repr=False)
    _hero_was_seated: bool = field(default=False, repr=False)
    _last_seated_stack: float | None = field(default=None, repr=False)
    _manual_leave_no_reseat: bool = field(default=False, repr=False)
    _short_leave_pending: bool = field(default=False, repr=False)
    _short_leave_saw_hand: bool = field(default=False, repr=False)
    _short_leave_armed_at: float = field(default=0.0, repr=False)
    _exit_tries: int = field(default=0, repr=False)
    _take_tries: int = field(default=0, repr=False)
    # Game kicked us after a short/zero stack — sit back down.
    _reseat_after_bust: bool = field(default=False, repr=False)
    # Learned from Intended Stack dialog when sitting (50 / 25 / etc.); survives reset().
    _table_max_buy_in: float | None = field(default=None, repr=False)
    _logged_table_buy_in: bool = field(default=False, repr=False)
    _unseated_idle_at: float = field(default=0.0, repr=False)
    _logged_seat_pick: str | None = field(default=None, repr=False)
    _planned_seat: str | None = field(default=None, repr=False)
    _im_back_clicked_at: float = field(default=0.0, repr=False)
    _logged_im_back: bool = field(default=False, repr=False)
    _cap_store: TableCapStore = field(default_factory=TableCapStore.default)
    _cap_key: str | None = field(default=None, repr=False)

    def consume_completed(self) -> TopUpResult | None:
        result = self._pending_result
        self._pending_result = None
        return result

    def table_buy_in(self, reader: RebetDomReader | None = None) -> float:
        """Table max buy-in: config wins when set, else learned/dialog."""
        if self.cfg.buy_in_chips > 0:
            return self.cfg.buy_in_chips
        if self._table_max_buy_in is not None and self._table_max_buy_in > 0:
            return self._table_max_buy_in
        if self._active_buy_in is not None and self._active_buy_in > 0:
            return self._active_buy_in
        if reader is not None:
            dom_max = read_intended_stack_max_buy_in(reader)
            if dom_max is not None:
                return dom_max
        return self.cfg.buy_in_chips

    def min_stack(self, reader: RebetDomReader | None = None) -> float:
        return self.table_buy_in(reader) * self.cfg.threshold

    def _persist_cap(self) -> None:
        """Write the dialog-sourced max for this table. Guesses never call this."""
        if self.cfg.buy_in_chips > 0:
            return
        if self._cap_key and self._table_max_buy_in and self._table_max_buy_in > 0:
            self._cap_store.set(self._cap_key, self._table_max_buy_in)

    def _apply_stored_table_cap(self, reader: RebetDomReader) -> None:
        """Stored max for this table outranks the config; a new table clears it."""
        if self.cfg.buy_in_chips > 0:
            self._cap_key = table_key_from_url(reader.page_url())
            return
        key = table_key_from_url(reader.page_url())
        if key != self._cap_key:
            self._cap_key = key
            self._table_max_buy_in = None
            self._active_buy_in = None
            self._logged_table_buy_in = False
        if self._table_max_buy_in is not None:
            return
        stored = self._cap_store.get(key)
        if stored is not None:
            self._table_max_buy_in = stored
            self._active_buy_in = stored

    def remember_table_buy_in(
        self, value: float | None, *, reader: RebetDomReader | None = None
    ) -> None:
        if self.cfg.buy_in_chips > 0:
            return
        if value is None or value <= 0:
            return
        self._table_max_buy_in = float(value)
        self._active_buy_in = float(value)

    def _sync_buy_in_from_dialog(self, reader: RebetDomReader) -> None:
        dom_max = read_intended_stack_max_buy_in(reader)
        if dom_max is not None:
            self.remember_table_buy_in(dom_max)
            self._persist_cap()

    def _log_learned_buy_in_once(
        self, reader: RebetDomReader | None, *, quiet: bool
    ) -> None:
        if self._logged_table_buy_in or self._table_max_buy_in is None:
            return
        buy = self._table_max_buy_in
        min_st = buy * self.cfg.threshold
        _log(
            f"★ Table buy-in {format_dollars(buy)} — rebuy when stack < "
            f"{format_dollars(min_st)} ({self.cfg.threshold:.0%} of max)",
            quiet=quiet,
        )
        if abs(buy - self.cfg.buy_in_chips) > 0.05:
            live = top_up_status_line(
                buy_in=buy,
                threshold=self.cfg.threshold,
                min_players=self.cfg.min_players_at_table,
                enabled=self.cfg.enabled,
            )
            if live:
                _log("  " + live, quiet=quiet)
        self._logged_table_buy_in = True

    def _clear_learned_buy_in_if_unseated(
        self,
        snap: HandSnapshot,
        reader: RebetDomReader,
        *,
        now: float,
    ) -> None:
        if self.phase != "idle":
            return
        if now < self._cooldown_until:
            return
        if _hero_effectively_seated(snap, reader, self.prefer_anchor):
            self._unseated_idle_at = 0.0
            return
        if self._unseated_idle_at <= 0:
            self._unseated_idle_at = now
            return
        if now - self._unseated_idle_at < UNSEATED_BUYIN_CLEAR_S:
            return
        self._table_max_buy_in = None
        self._logged_table_buy_in = False
        self._unseated_idle_at = 0.0

    def _infer_table_buy_in_from_hero_stack(
        self, snap: HandSnapshot, reader: RebetDomReader
    ) -> None:
        """When seated without a learned max, treat current stack as table cap if sensible."""
        if self._table_max_buy_in is not None:
            return
        if not _hero_effectively_seated(snap, reader, self.prefer_anchor):
            return
        stack = _hero_stack(snap)
        if stack is None or stack < 5:
            return
        fallback = self.cfg.buy_in_chips
        inferred = infer_table_buy_in_from_stacks(
            _occupied_stacks(snap), fallback=fallback
        )
        if inferred is not None:
            self.remember_table_buy_in(inferred)
            return
        lo = fallback * self.cfg.threshold - 0.5
        hi = fallback * 1.05 + 0.05
        if lo <= stack <= hi:
            self.remember_table_buy_in(fallback)

    def reset(self) -> None:
        self.phase = "idle"
        self.prefer_anchor = None
        self._clicked_leave = False
        self._clicked_exit = False
        self._clicked_take = False
        self._set_stack_max = False
        self._active_buy_in = None
        self._cooldown_until = 0.0
        self._stack_before = None
        self._reseat_flow = False
        self._picked_seat = None
        self._intended_buy_in = None
        self._leave_for_short_table = False
        self._exit_wait_until = 0.0
        self._short_table_join = False
        self._logged_seat_pick = None
        self._planned_seat = None
        self._im_back_clicked_at = 0.0
        self._logged_im_back = False
        self._short_leave_pending = False
        self._short_leave_saw_hand = False
        self._short_leave_armed_at = 0.0
        self._exit_tries = 0
        self._take_tries = 0

    def _reset_seat_choice(self) -> None:
        """Forget the seat we were trying so pick_seat chooses a fresh one."""
        self._planned_seat = None
        self._logged_seat_pick = None
        self._picked_seat = None
        self._clicked_take = False
        self._set_stack_max = False
        self._take_tries = 0

    def _idle_blocked(self, now: float) -> bool:
        """After a reseat/top-up, skip low-stack leave until stack/pot settle."""
        return now < self._cooldown_until

    def _hero_sitting_out(self, snap: HandSnapshot, reader: RebetDomReader) -> bool:
        hero = _confirmed_hero_seat(snap)
        if hero is not None and hero.away:
            return True
        return im_back_visible(reader)

    def _occupied_with_sitting_out_hero(
        self, snap: HandSnapshot, reader: RebetDomReader
    ) -> int:
        n = _occupied_seat_count(snap)
        hero = _confirmed_hero_seat(snap)
        if hero is not None and hero.occupied:
            return n
        if self._hero_sitting_out(snap, reader):
            return n + 1
        return n

    def _intend_to_leave_table(
        self, snap: HandSnapshot, reader: RebetDomReader
    ) -> bool:
        """True when a programmed leave is underway or the table is too short."""
        if self.phase in ("leave", "wait_exit", "exit_game"):
            return True
        if self._leave_for_short_table or self._manual_leave_no_reseat:
            return True
        min_p = self.cfg.min_players_at_table
        if min_p <= 0:
            return False
        sitting_out = self._hero_sitting_out(snap, reader)
        hero_seated = (
            _hero_effectively_seated(snap, reader, self.prefer_anchor) or sitting_out
        )
        if not hero_seated:
            return False
        n = self._occupied_with_sitting_out_hero(snap, reader)
        return not table_has_min_players(
            snap, min_p, hero_seated=True, occupied_count=n
        )

    def _maybe_click_im_back(
        self,
        reader: RebetDomReader,
        snap: HandSnapshot,
        *,
        now: float,
        quiet: bool,
        dry_run: bool,
    ) -> bool:
        """Click I'm Back after a timeout, unless we intend to leave."""
        if not im_back_visible(reader):
            self._im_back_clicked_at = 0.0
            self._logged_im_back = False
            return False
        if self._intend_to_leave_table(snap, reader):
            return False
        if now - self._im_back_clicked_at < IM_BACK_CLICK_GAP_S:
            return True
        res = click_im_back(reader, dry_run=dry_run)
        self._im_back_clicked_at = now
        if res.ok:
            if not self._logged_im_back:
                _log("★ Timed out — clicking I'm Back", quiet=quiet)
                self._logged_im_back = True
        else:
            _log(f"★ I'm Back click failed ({res.reason})", quiet=quiet)
        return True

    def _track_manual_leave_above_threshold(
        self,
        snap: HandSnapshot,
        reader: RebetDomReader,
    ) -> None:
        """User LEAVE SEAT while stack is healthy — do not auto pick a seat again."""
        hero_seated = _hero_effectively_seated(snap, reader, self.prefer_anchor)
        if hero_seated:
            self._manual_leave_no_reseat = False
            self._reseat_after_bust = False
            self._hero_was_seated = True
            stack = _hero_stack(snap)
            if stack is not None:
                self._last_seated_stack = stack
            return
        if (
            self._hero_was_seated
            and self.phase == "idle"
            and self._last_seated_stack is not None
        ):
            buy_in = self.table_buy_in(reader)
            if stack_below_top_up_threshold(
                self._last_seated_stack, self.cfg, buy_in_chips=buy_in
            ) or self._last_seated_stack <= 0.05:
                # Stacked or short: the table removes the seat, so sit again.
                self._reseat_after_bust = True
            else:
                self._manual_leave_no_reseat = True
        self._hero_was_seated = False

    def _arm(
        self, snap: HandSnapshot, phase: str, now: float, *, reseat: bool = False
    ) -> None:
        self.prefer_anchor = _hero_anchor(snap)
        if self._stack_before is None:
            stack = _hero_stack(snap)
            if stack is not None:
                self._stack_before = stack
            elif reseat:
                self._stack_before = 0.0
        self._reseat_flow = reseat
        # Always forget the previous seat attempt so a retry picks a fresh one.
        self._planned_seat = None
        self._logged_seat_pick = None
        self._picked_seat = None
        self._intended_buy_in = None
        self._take_tries = 0
        self.phase = phase
        self.started_at = now
        self.step_at = now
        self._clicked_leave = False
        self._clicked_take = False
        self._set_stack_max = False

    def tick(
        self,
        reader: RebetDomReader,
        snap: HandSnapshot,
        *,
        quiet: bool = False,
        dry_run: bool = False,
    ) -> bool:
        """Run top-up state machine. Returns True when poker actions should pause."""
        log_quiet = quiet
        tm = self.cfg.test_mode
        now = time.monotonic()
        if self._maybe_click_im_back(reader, snap, now=now, quiet=log_quiet, dry_run=dry_run):
            return True

        min_policy = self.cfg.min_players_at_table > 0
        if not min_policy and (not self.cfg.enabled or self.cfg.buy_in_chips <= 0):
            return False
        if auto_reseat_paused():
            if self.phase != "idle":
                self.reset()
            return False

        if self.phase == "idle":
            self._apply_stored_table_cap(reader)
            self._track_manual_leave_above_threshold(snap, reader)
            self._clear_learned_buy_in_if_unseated(snap, reader, now=now)
            if take_seat_visible(reader):
                self._sync_buy_in_from_dialog(reader)
            self._infer_table_buy_in_from_hero_stack(snap, reader)
            buy_in = self.table_buy_in(reader)
            if self._idle_blocked(now):
                return False

            min_p = self.cfg.min_players_at_table
            sitting_out = self._hero_sitting_out(snap, reader)
            occupied_n = self._occupied_with_sitting_out_hero(snap, reader)
            hero_seated = _hero_effectively_seated(
                snap, reader, self.prefer_anchor
            ) or sitting_out
            block_auto_reseat = self._manual_leave_no_reseat
            if (
                self._short_leave_pending
                and min_p > 0
                and hero_seated
                and table_has_min_players(
                    snap, min_p, hero_seated=True, occupied_count=occupied_n
                )
            ):
                self._short_leave_pending = False
                self._short_leave_saw_hand = False

            if (
                min_p > 0
                and not hero_seated
                and not block_auto_reseat
                and table_has_min_players(
                    snap, min_p, hero_seated=False, occupied_count=occupied_n
                )
            ):
                if take_seat_visible(reader):
                    self._sync_buy_in_from_dialog(reader)
                    self._arm(snap, "take", now, reseat=True)
                    self._short_table_join = True
                    self._log_learned_buy_in_once(reader, quiet=log_quiet)
                    _log(
                        f"★ Table fill: {min_p}+ players — take seat",
                        quiet=log_quiet,
                    )
                    return True
                self._arm(snap, "pick_seat", now, reseat=True)
                self._short_table_join = True
                _log(
                    f"★ Table fill: {min_p}+ players — sitting down",
                    quiet=log_quiet,
                )
                return True

            if (
                min_p > 0
                and hero_seated
                and not table_has_min_players(
                    snap, min_p, hero_seated=True, occupied_count=occupied_n
                )
                and not self.cfg.test_mode
            ):
                if _table_hand_in_progress(snap):
                    self._short_leave_saw_hand = True
                    return False
                if not self._short_leave_pending:
                    self._short_leave_pending = True
                    self._short_leave_saw_hand = False
                    self._short_leave_armed_at = now
                    n = _occupied_seat_count(snap)
                    _log(
                        f"★ Short table: {n} seated (leave at {min_p} or fewer) — "
                        f"one more hand, then leaving",
                        quiet=log_quiet,
                    )
                    return False
                if (
                    not self._short_leave_saw_hand
                    and now - self._short_leave_armed_at
                    < SHORT_TABLE_ONE_MORE_HAND_MAX_S
                ):
                    return False
                if leave_seat_visible(reader):
                    self._arm(snap, "leave", now)
                    self._leave_for_short_table = True
                    n = _occupied_seat_count(snap)
                    _log(
                        f"★ Short table: {n} seated (leave at {min_p} or fewer) — leaving",
                        quiet=log_quiet,
                    )
                    return True
                return True

            if (
                (self.cfg.auto_reseat_when_unseated or self._reseat_after_bust)
                and not block_auto_reseat
                and not _hero_effectively_seated(
                    snap, reader, self.prefer_anchor
                )
            ):
                if take_seat_visible(reader):
                    self._arm(snap, "take", now, reseat=True)
                    _step_log(
                        "★ Top-up: seat dialog open — set max + take seat",
                        log_quiet=log_quiet,
                        test_mode=tm,
                    )
                    return True
                self._arm(snap, "pick_seat", now, reseat=True)
                if self._reseat_after_bust:
                    _log(
                        "★ Stacked: seat removed — sitting down again",
                        quiet=log_quiet,
                    )
                else:
                    _step_log(
                        "★ Top-up: unseated — rejoining table",
                        log_quiet=log_quiet,
                        test_mode=tm,
                    )
                return True

            if self.cfg.test_mode:
                if take_seat_visible(reader):
                    self._arm(snap, "take", now)
                    _step_log(
                        "★ Top-up [test]: seat dialog open — set max + take seat",
                        log_quiet=log_quiet,
                        test_mode=tm,
                    )
                    return True
                if leave_seat_visible(reader) and needs_top_up(
                    snap, self.cfg, buy_in_chips=buy_in
                ):
                    self._arm(snap, "leave", now)
                    _step_log(
                        "★ Top-up [test]: low stack + leave visible — starting",
                        log_quiet=log_quiet,
                        test_mode=tm,
                    )
                    return True
                return False
            self._log_learned_buy_in_once(reader, quiet=log_quiet)
            if not needs_top_up(snap, self.cfg, buy_in_chips=buy_in):
                return False
            if snap.hero_to_act or _hero_in_active_hand(snap):
                return False
            if leave_seat_visible(reader):
                self._arm(snap, "leave", now)
                self._leave_for_short_table = False
                return True
            # Folded with low stack: pause until LEAVE SEAT appears (same hand).
            if snap.hero_folded:
                return True
            return False

        if self.phase == "wait_exit":
            if now < self._exit_wait_until:
                return True
            self.phase = "exit_game"
            self.started_at = now
            self.step_at = now
            self._clicked_exit = False
            self._exit_tries = 0
            _log(
                "★ Short table: waited 10s — exiting table",
                quiet=log_quiet,
            )
            return True

        if now - self.started_at > STEP_TIMEOUT_S:
            seated = _hero_seated(snap, self.prefer_anchor, anchor_fallback=True)
            if seated:
                _step_log(
                    "★ Top-up: timed out — resuming play",
                    log_quiet=log_quiet,
                    test_mode=tm,
                )
                self.reset()
                return False
            if auto_reseat_paused() or not self._reseat_flow:
                _step_log(
                    "★ Top-up: timed out — gave up reseat",
                    log_quiet=log_quiet,
                    test_mode=tm,
                )
                self.reset()
                return False
            _step_log(
                "★ Top-up: timed out — retry reseat",
                log_quiet=log_quiet,
                test_mode=tm,
            )
            self._arm(snap, "pick_seat", now, reseat=True)
            return True

        if self.phase == "leave":
            if not self._clicked_leave:
                res = click_leave_seat(reader, dry_run=dry_run)
                self._clicked_leave = True
                self.step_at = now
                if not res.ok:
                    _log(f"★ Top-up: leave failed ({res.reason})", quiet=log_quiet)
            if (
                not _hero_seated(snap, self.prefer_anchor, anchor_fallback=True)
                or not leave_seat_visible(reader)
            ):
                if self._leave_for_short_table:
                    self._leave_for_short_table = False
                    self.phase = "wait_exit"
                    self.started_at = now
                    self.step_at = now
                    self._exit_wait_until = now + SHORT_TABLE_EXIT_WAIT_S
                    self._clicked_exit = False
                    self._manual_leave_no_reseat = True
                    _log(
                        "★ Short table: left seat — waiting 10s before exit",
                        quiet=log_quiet,
                    )
                    return True
                else:
                    min_p = self.cfg.min_players_at_table
                    if min_p > 0 and not table_has_min_players(
                        snap, min_p, hero_seated=False
                    ):
                        self.reset()
                    else:
                        self._reseat_flow = True
                        self.phase = "pick_seat"
                        self.step_at = now
            return True

        if self.phase == "exit_game":
            if dry_run:
                self.reset()
                self._manual_leave_no_reseat = True
                _log("★ Short table: exited table (dry run)", quiet=log_quiet)
                return True
            if now - self.step_at >= EXIT_RETRY_GAP_S:
                if self._exit_tries >= EXIT_MAX_TRIES:
                    self.reset()
                    self._manual_leave_no_reseat = True
                    _log(
                        f"★ Short table: exit gave up after {EXIT_MAX_TRIES} tries — "
                        f"seat is left, staying off this table",
                        quiet=log_quiet,
                    )
                    return True
                res = click_exit_game(reader, dry_run=dry_run)
                self.step_at = now
                self._exit_tries += 1
                if res.ok:
                    click_leave_game_confirm(reader, dry_run=dry_run)
                    self.reset()
                    self._manual_leave_no_reseat = True
                    _log("★ Short table: exited table", quiet=log_quiet)
                else:
                    _log(
                        f"★ Short table: exit failed ({res.reason}) — retry "
                        f"{self._exit_tries}/{EXIT_MAX_TRIES}",
                        quiet=log_quiet,
                    )
            return True

        if self.phase == "pick_seat":
            if _hero_effectively_seated(snap, reader, self.prefer_anchor):
                _step_log(
                    "★ Top-up: already seated — not picking another seat",
                    log_quiet=log_quiet,
                    test_mode=tm,
                )
                self.phase = "wait_seated"
                self.step_at = now
                return True
            min_p = self.cfg.min_players_at_table
            if min_p > 0 and not table_has_min_players(
                snap,
                min_p,
                hero_seated=False,
                occupied_count=self._occupied_with_sitting_out_hero(snap, reader),
            ):
                if not self._short_table_join or not _hero_seated(
                    snap, self.prefer_anchor, anchor_fallback=True
                ):
                    self.reset()
                    return False
            if take_seat_visible(reader):
                self._sync_buy_in_from_dialog(reader)
                self._log_learned_buy_in_once(reader, quiet=log_quiet)
                self.phase = "take"
                self.step_at = now
                return True
            if now - self.step_at >= PICK_SEAT_POLL_S:
                from src.actuation.seat_pick import open_seat_anchors, pick_seat

                open_now = {str(n) for n in open_seat_anchors(snap)}
                if self._planned_seat and open_now and self._planned_seat not in open_now:
                    self._planned_seat = None
                    self._logged_seat_pick = None
                if self._planned_seat is None:
                    pick = pick_seat(
                        snap, buy_in_chips=self.table_buy_in(reader)
                    )
                    if pick is not None:
                        self._planned_seat = pick.anchor
                        if self._logged_seat_pick != pick.anchor:
                            _log(pick.console_line(), quiet=log_quiet)
                            self._logged_seat_pick = pick.anchor
                prefs: list[int | str] = []
                if self._planned_seat:
                    prefs.append(self._planned_seat)
                elif self.prefer_anchor and self.prefer_anchor.isdigit():
                    prefs.append(self.prefer_anchor)
                res = click_empty_seat(
                    reader, prefer_anchors=prefs, dry_run=dry_run
                )
                if res.ok:
                    self._picked_seat = res.label
                    _step_log(
                        f"★ Top-up: clicked open seat {res.label}",
                        log_quiet=log_quiet,
                        test_mode=tm,
                    )
                    self.phase = "take"
                    self.step_at = now
                    self._clicked_take = False
                    self._sync_buy_in_from_dialog(reader)
                else:
                    if res.reason not in ("no_empty_seat", "dry_run"):
                        _log(
                            f"★ Top-up: open seat click failed ({res.reason})",
                            quiet=log_quiet,
                        )
                    self.step_at = now
            return True

        if self.phase == "take":
            if _hero_effectively_seated(snap, reader, self.prefer_anchor):
                self.phase = "wait_seated"
                self.step_at = now
                return True
            self._sync_buy_in_from_dialog(reader)
            dialog_up = take_seat_visible(reader)
            if not dialog_up:
                # Dialog gone and we are not seated: the seat was taken by
                # somebody else. Do not wait for STEP_TIMEOUT_S - re-pick now.
                if now - self.step_at >= POLL_GAP_S:
                    _log(
                        f"★ Top-up: seat {self._picked_seat} taken - picking another",
                        quiet=log_quiet,
                    )
                    self._reset_seat_choice()
                    self.phase = "pick_seat"
                    self.step_at = now
                return True
            if dialog_up:
                if not self._set_stack_max:
                    fallback = self.table_buy_in(reader)
                    res = set_intended_stack_to_max(
                        reader, fallback_max=fallback, dry_run=dry_run
                    )
                    self._set_stack_max = True
                    self.step_at = now
                    if res.ok:
                        shown = res.label if res.label else f"{fallback:.0f}"
                        _step_log(
                            f"★ Top-up: intended stack set to {shown}",
                            log_quiet=log_quiet,
                            test_mode=tm,
                        )
                        if res.label:
                            try:
                                val = float(res.label)
                                self._intended_buy_in = val
                                self.remember_table_buy_in(val)
                                self._persist_cap()
                            except ValueError:
                                pass
                        else:
                            self._intended_buy_in = float(fallback)
                            self.remember_table_buy_in(float(fallback))
                            self._persist_cap()
                    else:
                        _log(
                            f"★ Top-up: set stack failed ({res.reason}) — trying take seat",
                            quiet=log_quiet,
                        )
                if not self._clicked_take and now - self.step_at >= POLL_GAP_S:
                    if self._take_tries >= TAKE_SEAT_MAX_TRIES:
                        _log(
                            f"★ Top-up: take seat refused {self._take_tries}x - picking another",
                            quiet=log_quiet,
                        )
                        self._reset_seat_choice()
                        self.phase = "pick_seat"
                        self.step_at = now
                        return True
                    res = click_take_seat(reader, dry_run=dry_run)
                    self.step_at = now
                    self._take_tries += 1
                    if res.ok:
                        self._clicked_take = True
                        self.phase = "wait_seated"
                    else:
                        _log(
                            f"★ Top-up: take seat failed ({res.reason})",
                            quiet=log_quiet,
                        )
            return True

        if self.phase == "wait_seated":
            if not _hero_effectively_seated(snap, reader, self.prefer_anchor):
                if (
                    now - self.step_at >= POLL_GAP_S
                    and not take_seat_visible(reader)
                    and not leave_seat_visible(reader)
                ):
                    _log(
                        f"★ Top-up: seat {self._picked_seat} not granted - picking another",
                        quiet=log_quiet,
                    )
                    self._reset_seat_choice()
                    self.phase = "pick_seat"
                    self.step_at = now
                return True
            hero = _confirmed_hero_seat(snap)
            stack = float(hero.stack) if hero is not None and hero.stack is not None else None
            seated_ok = hero is not None and hero.occupied
            if not seated_ok and leave_seat_visible(reader):
                seated_ok = True
            if self._intended_buy_in is not None:
                self.remember_table_buy_in(self._intended_buy_in)
            if self._table_max_buy_in is not None:
                min_need = self._table_max_buy_in * self.cfg.threshold
            elif self._intended_buy_in is not None:
                min_need = self._intended_buy_in * self.cfg.threshold
            else:
                min_need = self.min_stack(reader)
            if seated_ok and stack is not None and stack >= min_need - 0.05:
                if self._pending_result is not None:
                    return True
                before = self._stack_before if self._stack_before is not None else stack
                done = TopUpResult(
                    stack_before=float(before),
                    stack_after=float(stack),
                    seat_anchor=self._picked_seat,
                    buy_in_chips=self._intended_buy_in or self._table_max_buy_in,
                    reseat=self._reseat_flow,
                )
                cooldown = now + POST_TOP_UP_COOLDOWN_S
                self.reset()
                self._cooldown_until = cooldown
                self._pending_result = done
                return False
            return True

        self.reset()
        return False