"""Leave and re-buy when stack falls below a fraction of table buy-in."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from src.actuation.dom_clicker import (
    click_empty_seat,
    click_leave_seat,
    click_take_seat,
    click_tcm_button,
    leave_seat_visible,
    read_intended_stack_max_buy_in,
    set_intended_stack_to_max,
    take_seat_visible,
)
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
POST_TOP_UP_COOLDOWN_S = 12.0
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
    # Hero + (min-1) opponents minimum (4 = leave at 3-handed, sit when 4+ seated).
    min_players_at_table: int = 0


def top_up_config_from_dom(dom: DomConfig) -> TopUpConfig:
    return TopUpConfig(
        enabled=dom.top_up_enabled,
        buy_in_chips=dom.top_up_buy_in_chips,
        threshold=dom.top_up_threshold,
        auto_reseat_when_unseated=dom.top_up_auto_reseat_when_unseated,
        min_players_at_table=dom.min_players_at_table,
    )


def _occupied_seat_count(snap: HandSnapshot) -> int:
    n = snap.occupied_seat_count
    if n > 0:
        return n
    return sum(1 for s in snap.seats.values() if s.occupied)


def table_has_min_players(
    snap: HandSnapshot, min_players: int, *, hero_seated: bool
) -> bool:
    """min_players includes hero when seated; when out, need enough others to reach that total."""
    if min_players <= 0:
        return True
    n = _occupied_seat_count(snap)
    if hero_seated:
        return n >= min_players
    return n >= min_players - 1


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
    """Snapshot + LEAVE SEAT button — avoids double seat clicks when DOM lags."""
    if _hero_seated(snap, prefer_anchor, anchor_fallback=True):
        return True
    return leave_seat_visible(reader)


def _hero_anchor(snap: HandSnapshot) -> str | None:
    hero = _confirmed_hero_seat(snap)
    if hero is not None:
        return hero.anchor
    return None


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
    return stack < buy_in * cfg.threshold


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
    _short_table_join: bool = field(default=False, repr=False)

    def consume_completed(self) -> TopUpResult | None:
        result = self._pending_result
        self._pending_result = None
        return result

    def table_buy_in(self, reader: RebetDomReader | None = None) -> float:
        """Table max buy-in: seat-dialog max when open, else config default."""
        if self._active_buy_in is not None and self._active_buy_in > 0:
            return self._active_buy_in
        if reader is not None:
            dom_max = read_intended_stack_max_buy_in(reader)
            if dom_max is not None:
                return dom_max
        return self.cfg.buy_in_chips

    def min_stack(self, reader: RebetDomReader | None = None) -> float:
        return self.table_buy_in(reader) * self.cfg.threshold

    def _sync_buy_in_from_dialog(self, reader: RebetDomReader) -> None:
        dom_max = read_intended_stack_max_buy_in(reader)
        if dom_max is not None:
            self._active_buy_in = dom_max

    def reset(self) -> None:
        self.phase = "idle"
        self.prefer_anchor = None
        self._clicked_leave = False
        self._clicked_take = False
        self._set_stack_max = False
        self._active_buy_in = None
        self._cooldown_until = 0.0
        self._stack_before = None
        self._reseat_flow = False
        self._picked_seat = None
        self._intended_buy_in = None
        self._leave_for_short_table = False
        self._short_table_join = False

    def _idle_blocked(self, now: float) -> bool:
        return self.cfg.test_mode and now < self._cooldown_until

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
        if not reseat:
            self._picked_seat = None
            self._intended_buy_in = None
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
        min_policy = self.cfg.min_players_at_table > 0
        if not min_policy and (not self.cfg.enabled or self.cfg.buy_in_chips <= 0):
            return False
        if auto_reseat_paused():
            if self.phase != "idle":
                self.reset()
            return False

        log_quiet = quiet
        tm = self.cfg.test_mode
        now = time.monotonic()
        if self.phase == "idle":
            buy_in = self.table_buy_in(reader)
            if self._idle_blocked(now):
                return False

            min_p = self.cfg.min_players_at_table
            hero_seated = _hero_effectively_seated(
                snap, reader, self.prefer_anchor
            )

            if (
                min_p > 0
                and not hero_seated
                and table_has_min_players(snap, min_p, hero_seated=False)
            ):
                if take_seat_visible(reader):
                    self._arm(snap, "take", now, reseat=True)
                    self._short_table_join = True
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
                and not table_has_min_players(snap, min_p, hero_seated=True)
                and not self.cfg.test_mode
            ):
                action_labels = {lbl.upper() for lbl in snap.action_labels}
                if snap.hero_to_act and "FOLD" in action_labels:
                    click_tcm_button(reader, "FOLD", dry_run=dry_run)
                    return True
                if not snap.hero_to_act and leave_seat_visible(reader):
                    self._arm(snap, "leave", now)
                    self._leave_for_short_table = True
                    n = _occupied_seat_count(snap)
                    _log(
                        f"★ Short table: {n} seated (need {min_p}) — leaving",
                        quiet=log_quiet,
                    )
                    return True
                if snap.hero_folded or not table_has_min_players(
                    snap, min_p, hero_seated=True
                ):
                    return True

            if (
                self.cfg.auto_reseat_when_unseated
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
            if not needs_top_up(snap, self.cfg, buy_in_chips=buy_in):
                return False
            if snap.hero_to_act:
                return False
            if leave_seat_visible(reader):
                self._arm(snap, "leave", now)
                self._leave_for_short_table = False
                return True
            # Folded with low stack: pause until LEAVE SEAT appears (same hand).
            if snap.hero_folded:
                return True
            return False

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
                    self.reset()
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
                snap, min_p, hero_seated=False
            ):
                if not self._short_table_join or not _hero_seated(
                    snap, self.prefer_anchor, anchor_fallback=True
                ):
                    self.reset()
                    return False
            if take_seat_visible(reader):
                self.phase = "take"
                self.step_at = now
                return True
            if now - self.step_at >= PICK_SEAT_POLL_S:
                pref = (
                    int(self.prefer_anchor)
                    if self.prefer_anchor and self.prefer_anchor.isdigit()
                    else None
                )
                res = click_empty_seat(reader, prefer_anchor=pref, dry_run=dry_run)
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
            if take_seat_visible(reader):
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
                                self._active_buy_in = float(res.label)
                                self._intended_buy_in = float(res.label)
                            except ValueError:
                                pass
                        else:
                            self._intended_buy_in = float(fallback)
                    else:
                        _log(
                            f"★ Top-up: set stack failed ({res.reason}) — trying take seat",
                            quiet=log_quiet,
                        )
                if not self._clicked_take and now - self.step_at >= POLL_GAP_S:
                    res = click_take_seat(reader, dry_run=dry_run)
                    self._clicked_take = True
                    self.step_at = now
                    if res.ok:
                        self.phase = "wait_seated"
                    else:
                        _log(
                            f"★ Top-up: take seat failed ({res.reason})",
                            quiet=log_quiet,
                        )
            return True

        if self.phase == "wait_seated":
            if not _hero_effectively_seated(snap, reader, self.prefer_anchor):
                return True
            hero = _confirmed_hero_seat(snap)
            stack = float(hero.stack) if hero is not None and hero.stack is not None else None
            seated_ok = hero is not None and hero.occupied
            if not seated_ok and leave_seat_visible(reader):
                seated_ok = True
            if seated_ok and stack is not None and stack >= self.min_stack(reader):
                before = self._stack_before if self._stack_before is not None else stack
                done = TopUpResult(
                    stack_before=float(before),
                    stack_after=float(stack),
                    seat_anchor=self._picked_seat,
                    buy_in_chips=self._intended_buy_in,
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