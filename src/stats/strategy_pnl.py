"""Aggregate per-strategy profit from RebetKiller JSONL logs (BB)."""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from src.config import ROOT

UNDATED_DAY_KEY = "__undated__"
# hand_pnl rows without ts — bucket on this ISO date.
LEGACY_HAND_PNL_DAY = "2026-12-25"


def _pnl_daily_timezone():
    """US Eastern for daily rows (hand_pnl ts is UTC). Falls back if tzdata missing (Windows)."""
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo("America/New_York")
    except Exception:
        return timezone(timedelta(hours=-5))


PNL_DAILY_TIMEZONE = _pnl_daily_timezone()
# Profitability canvas: hero won the pot and profit above this (bb) → screenshot.
DAILY_BIG_HAND_MIN_BB = 40.0
# Chrome / Brave / Private tables: 100 chip buy-in, ~80 chip top-up rebuy.
TABLE_BUY_IN_CHIPS = 100.0
TABLE_REBUY_CHIPS = 80.0
# Play-money table posted BB 2; real-money sessions use smaller blinds.
FAKE_MONEY_BB_SIZE = 2.0
DAY_RESTART_NAME = "pnl_day_restart.json"

from src.strategy.strategy_names import (
    is_pairs_axs_54s_plus,
    normalize_strategy_for_stats,
)


@dataclass
class StrategyPnlSummary:
    strategy: str
    hands: int = 0
    profit_chips: float = 0.0
    profit_bb: float = 0.0
    cumulative_bb: list[float] = field(default_factory=list)
    hand_numbers: list[int | None] = field(default_factory=list)

    @property
    def bb_per_100(self) -> float | None:
        if self.hands <= 0:
            return None
        return (self.profit_bb / self.hands) * 100.0


@dataclass
class DayPnlSummary:
    date: str
    hands: int = 0
    flop_hands: int = 0
    profit_chips: float = 0.0
    profit_bb: float = 0.0
    wins: int = 0
    losses: int = 0
    breakeven: int = 0
    cumulative_bb: list[float] = field(default_factory=list)
    # Local time-of-day ("HH:MM") per hand, aligned with cumulative_bb.
    times: list[str | None] = field(default_factory=list)

    @property
    def bb_per_100(self) -> float | None:
        if self.hands <= 0:
            return None
        return (self.profit_bb / self.hands) * 100.0


@dataclass
class BigWinHand:
    day: str
    profit_bb: float
    profit_chips: float
    hand_max_pot: float
    hand_number: int | None
    hand_history: str | None
    win_screenshot: str | None
    log_seq: int
    ts: str | None = None
    dashboard_test_capture: bool = False


@dataclass
class PnlReport:
    strategies: dict[str, StrategyPnlSummary] = field(default_factory=dict)
    daily: dict[str, DayPnlSummary] = field(default_factory=dict)
    big_wins: list[BigWinHand] = field(default_factory=list)
    default_strategy: str | None = None
    source_path: str | None = None
    source_paths: list[str] = field(default_factory=list)
    hand_pnl_rows: int = 0
    chip_usd_per_chip: float = 1.0
    _hand_pnl_seq: int = 0
    _seen_hands: set[tuple] = field(default_factory=set)
    accounts: dict[str, Any] = field(default_factory=dict)

    def sorted_daily(self) -> list[DayPnlSummary]:
        """One row per month-day (report TZ) so clock-skew years do not duplicate chart columns."""
        merged: dict[str, DayPnlSummary] = {}
        rows = sorted(
            self.daily.values(),
            key=lambda r: LEGACY_HAND_PNL_DAY if r.date == UNDATED_DAY_KEY else r.date,
        )
        for row in rows:
            iso = LEGACY_HAND_PNL_DAY if row.date == UNDATED_DAY_KEY else row.date
            bucket = iso[5:] if len(iso) >= 10 else iso
            if bucket not in merged:
                merged[bucket] = DayPnlSummary(
                    date=iso,
                    hands=row.hands,
                    flop_hands=row.flop_hands,
                    profit_chips=row.profit_chips,
                    profit_bb=row.profit_bb,
                    wins=row.wins,
                    losses=row.losses,
                    breakeven=row.breakeven,
                    cumulative_bb=list(row.cumulative_bb),
                    times=list(row.times),
                )
                continue
            cur = merged[bucket]
            if iso > cur.date:
                cur.date = iso
            cur.hands += row.hands
            cur.flop_hands += row.flop_hands
            cur.profit_chips += row.profit_chips
            cur.profit_bb += row.profit_bb
            cur.wins += row.wins
            cur.losses += row.losses
            cur.breakeven += row.breakeven
            base = cur.cumulative_bb[-1] if cur.cumulative_bb else 0.0
            cur.cumulative_bb.extend(base + x for x in row.cumulative_bb)
            cur.times.extend(row.times)
        return sorted(merged.values(), key=lambda r: r.date)

    def daily_top_wins(self) -> dict[str, list[dict[str, Any]]]:
        """All winning hands over DAILY_BIG_HAND_MIN_BB per report day (merged month-day buckets)."""
        groups: dict[str, list[BigWinHand]] = {}
        for win in self.big_wins:
            bucket = _day_bucket(win.day)
            groups.setdefault(bucket, []).append(win)
        out: dict[str, list[dict[str, Any]]] = {}
        for wins in groups.values():
            display_date = max(w.day for w in wins)
            ranked = sorted(wins, key=lambda w: w.profit_bb, reverse=True)
            out[display_date] = [
                {
                    "id": str(w.log_seq),
                    "ts": w.ts,
                    "hand_number": w.hand_number,
                    "profit_bb": round(w.profit_bb, 2),
                    "profit_chips": round(w.profit_chips, 2),
                    "hand_max_pot": round(w.hand_max_pot, 2),
                    "hand_history": w.hand_history,
                    "screenshot_data_url": _screenshot_data_url(w.win_screenshot),
                    "is_test_capture": w.dashboard_test_capture,
                }
                for w in ranked
            ]
        return dict(sorted(out.items(), key=lambda kv: kv[0]))

    def to_dict(self) -> dict[str, Any]:
        paths = self.source_paths or (
            [self.source_path] if self.source_path else []
        )
        return {
            "source_path": self.source_path or (" + ".join(paths) if paths else None),
            "source_paths": paths,
            "default_strategy": self.default_strategy,
            "hand_pnl_rows": self.hand_pnl_rows,
            "chip_usd_per_chip": self.chip_usd_per_chip,
            "daily": [
                {
                    "date": d.date,
                    "hands": d.hands,
                    "flop_hands": d.flop_hands,
                    "profit_chips": round(d.profit_chips, 2),
                    "profit_bb": round(d.profit_bb, 2),
                    "profit_usd": round(d.profit_chips * self.chip_usd_per_chip, 2),
                    "bb_per_100": (
                        round(d.bb_per_100, 1) if d.bb_per_100 is not None else None
                    ),
                    "wins": d.wins,
                    "losses": d.losses,
                    "breakeven": d.breakeven,
                    "cumulative_bb": [round(x, 4) for x in d.cumulative_bb],
                    "times": d.times,
                    "time_start": _day_time_window(d.times, d.date)[0],
                    "time_end": _day_time_window(d.times, d.date)[1],
                }
                for d in self.sorted_daily()
            ],
            "daily_top_wins": self.daily_top_wins(),
            "accounts": self.accounts,
            "strategies": {
                k: {
                    "hands": v.hands,
                    "profit_chips": round(v.profit_chips, 2),
                    "profit_bb": round(v.profit_bb, 4),
                    "bb_per_100": (
                        round(v.bb_per_100, 2) if v.bb_per_100 is not None else None
                    ),
                    "cumulative_bb": [round(x, 4) for x in v.cumulative_bb],
                    "hand_numbers": v.hand_numbers,
                }
                for k, v in sorted(self.strategies.items())
            },
        }


def iter_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def _parse_record_ts(rec: dict[str, Any]) -> datetime | None:
    ts = rec.get("ts")
    if not ts or not isinstance(ts, str):
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _day_key_from_record(rec: dict[str, Any]) -> str:
    ts = rec.get("ts")
    if not ts or not isinstance(ts, str):
        return LEGACY_HAND_PNL_DAY
    today = datetime.now(PNL_DAILY_TIMEZONE).date()
    dt = _parse_record_ts(rec)
    if dt is not None:
        day = dt.astimezone(PNL_DAILY_TIMEZONE).date()
    elif len(ts) >= 10 and ts[4] == "-" and ts[7] == "-":
        day = datetime.fromisoformat(ts[:10]).date()
    else:
        return LEGACY_HAND_PNL_DAY
    # Mis-set clocks can log hand_pnl in the future; bucket with today (report TZ).
    if day > today:
        return today.isoformat()
    return day.isoformat()


def _day_bucket(iso: str) -> str:
    day = LEGACY_HAND_PNL_DAY if iso == UNDATED_DAY_KEY else iso
    return day[5:] if len(day) >= 10 else day


_SCREENSHOT_EMBED_MAX_BYTES = 1_500_000
# Keep table captures near native size; only shrink unusually large frames.
_SCREENSHOT_EMBED_MAX_EDGE = 1920
_SCREENSHOT_JPEG_QUALITY = 92


def _screenshot_data_url(relative_path: str | None) -> str | None:
    if not relative_path:
        return None
    path = ROOT.joinpath(*relative_path.replace("\\", "/").split("/"))
    if not path.is_file():
        return None
    data = path.read_bytes()
    try:
        from io import BytesIO

        from PIL import Image

        img = Image.open(BytesIO(data)).convert("RGB")
        img.thumbnail(
            (_SCREENSHOT_EMBED_MAX_EDGE, _SCREENSHOT_EMBED_MAX_EDGE),
            Image.Resampling.LANCZOS,
        )
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=_SCREENSHOT_JPEG_QUALITY, optimize=True)
        encoded = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{encoded}"
    except Exception:
        # Raw PNG embed only when the file is already small enough for the canvas.
        if len(data) > _SCREENSHOT_EMBED_MAX_BYTES:
            return None
        encoded = base64.b64encode(data).decode("ascii")
        return f"data:image/png;base64,{encoded}"


def _attach_hand_history_from_hand_end(records: list[dict[str, Any]]) -> None:
    """Older logs wrote hand_pnl before hand_end; copy action_line onto wins."""
    ends: dict[Any, str] = {}
    for rec in records:
        if rec.get("event") == "hand_end":
            line = rec.get("action_line")
            if line:
                ends[rec.get("hand_number")] = str(line)
    for rec in records:
        if rec.get("event") != "hand_pnl" or rec.get("hand_history"):
            continue
        hist = ends.get(rec.get("hand_number"))
        if hist:
            rec["hand_history"] = hist


def _day_time_window(
    times: list[str | None], date_iso: str
) -> tuple[str | None, str | None]:
    """Axis span: first logged hour -> now (today) or last hand (past days)."""
    stamps = [t for t in times if t]
    if not stamps:
        return None, None
    start = stamps[0].split(":")[0].zfill(2) + ":00"
    now = datetime.now(PNL_DAILY_TIMEZONE)
    if date_iso == now.date().isoformat():
        end = now.strftime("%H:%M")
    else:
        end = stamps[-1]
    if end < start:
        end = start
    return start, end


def _touch_day(report: PnlReport, day: str) -> DayPnlSummary:
    if day not in report.daily:
        report.daily[day] = DayPnlSummary(date=day)
    return report.daily[day]


def _touch(report: PnlReport, strategy: str) -> StrategyPnlSummary:
    if strategy not in report.strategies:
        report.strategies[strategy] = StrategyPnlSummary(strategy=strategy)
    return report.strategies[strategy]


def discover_watch_logs(runs_dir: Path) -> list[Path]:
    """All account watch logs (Brave/Chrome plus team_*.jsonl) under runs/."""
    if not runs_dir.is_dir():
        return []
    paths = list(runs_dir.glob("dom_watch*.jsonl"))
    paths.extend(runs_dir.glob("team_*.jsonl"))
    return sorted(set(paths))


def _skip_fake_money_hand(rec: dict[str, Any]) -> bool:
    """Drop the BB=2 play-money game from dashboard P&L."""
    try:
        bb = float(rec.get("bb_size") or 0.0)
    except (TypeError, ValueError):
        return False
    return abs(bb - FAKE_MONEY_BB_SIZE) < 0.01


def load_day_restart(runs_dir: Path) -> tuple[str, datetime] | None:
    """Return (Eastern day, UTC start) when today's dashboard was restarted."""
    path = runs_dir / DAY_RESTART_NAME
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    day = str(data.get("day") or "")
    started = _parse_record_ts({"ts": data.get("started_at")})
    if len(day) < 10 or started is None:
        return None
    return day, started


def write_day_restart(
    *,
    runs_dir: Path,
    started_at: datetime | None = None,
) -> Path:
    """Ignore this Eastern day's earlier hands and screenshots from now on."""
    started = started_at or datetime.now(timezone.utc)
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    day = started.astimezone(PNL_DAILY_TIMEZONE).date().isoformat()
    path = runs_dir / DAY_RESTART_NAME
    path.write_text(
        json.dumps(
            {
                "day": day,
                "started_at": started.isoformat(),
                "note": "Dashboard today restarted; earlier hands and screenshots ignored.",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return path


def _restart_dir_for_paths(paths: list[Path]) -> Path | None:
    dirs: list[Path] = []
    for path in paths:
        parent = path.parent
        if parent.is_dir():
            dirs.append(parent)
    for folder in dirs:
        if (folder / DAY_RESTART_NAME).is_file():
            return folder
    return dirs[0] if dirs else None


def _skip_day_restart_hand(
    rec: dict[str, Any],
    restart: tuple[str, datetime] | None,
) -> bool:
    """Drop hands from the restarted day that finished before the cutoff."""
    if restart is None:
        return False
    day, started = restart
    if _day_key_from_record(rec) != day:
        return False
    ts = _parse_record_ts(rec)
    if ts is None:
        return True
    return ts < started


def _sanitize_logged_hand_pnl(rec: dict[str, Any]) -> tuple[float, float]:
    """Drop obvious table buy-ins from older logs that lack pot/invest metadata."""
    from src.stats.hand_pnl_console import hand_pnl_skip_top_up_artifact

    profit_chips = float(rec.get("profit_chips") or 0.0)
    bb = float(rec.get("bb_size") or 0.0)
    if bb <= 0.01:
        bb = 0.5
    profit_bb = float(rec.get("profit_bb") or (profit_chips / bb))

    max_pot = rec.get("hand_max_pot")
    invested = float(rec.get("hero_invested_chips") or 0.0)
    buy_ex = float(rec.get("buy_in_excluded_chips") or 0.0)
    saw_flop = bool(rec.get("hero_saw_flop"))
    pot_f = float(max_pot) if max_pot is not None else 0.0
    if hand_pnl_skip_top_up_artifact(
        saw_flop=saw_flop,
        profit_chips=profit_chips,
        bb_size=bb,
        max_pot=pot_f,
        buy_in_excluded_chips=buy_ex,
        hero_invested_chips=invested,
    ):
        return 0.0, 0.0
    start = rec.get("hero_stack_start")
    end = rec.get("hero_stack_end")
    stack_delta = (
        float(end) - float(start)
        if start is not None and end is not None
        else profit_chips
    )

    if profit_chips > 0 and max_pot is not None:
        pot = float(max_pot)
        # Pot 0 means DOM did not report a hand pot — do not cap real stack wins to zero.
        # Tiny pot vs large stack win = end-of-hand DOM flicker; trust stack delta.
        pot_plausible = pot >= max(stack_delta * 0.5, bb * 3)
        if (
            pot > 0.01
            and pot_plausible
            and buy_ex < 0.01
            and stack_delta > pot + bb * 0.05
        ):
            profit_chips = max(-stack_delta, pot - invested)
            profit_chips = min(profit_chips, stack_delta)
            profit_bb = profit_chips / bb
    elif profit_chips > 0 and max_pot is None and buy_ex < 0.01:
        # Legacy rows before hand_max_pot — table rebuy (~80 chips @ 100 max buy-in).
        if profit_chips >= TABLE_REBUY_CHIPS * 0.9:
            profit_chips = 0.0
            profit_bb = 0.0

    # Leave/reseat can drop the stack to a new buy-in (99 → 50) on a fold.
    # A hand cannot lose more chips than hero put in, and a fold cannot lose
    # more than the pot that was actually contested.
    if (
        profit_chips < 0
        and rec.get("hero_invested_chips") is not None
        and (-profit_chips) > invested + bb
        and max_pot is not None
        and pot_f > 0.01
        and (-profit_chips) > pot_f + bb
    ):
        profit_chips = -invested if invested > 0.01 else 0.0
        profit_bb = profit_chips / bb

    return profit_chips, profit_bb


def _apply_hand_pnl_record(
    report: PnlReport,
    rec: dict[str, Any],
    *,
    found_default: str | None,
    default_strategy: str | None,
    day_restart: tuple[str, datetime] | None = None,
) -> str | None:
    if rec.get("event") == "session_start" and rec.get("strategy"):
        found_default = normalize_strategy_for_stats(str(rec["strategy"]))
        # Keep the main pairs strategy as dashboard default when team logs load later.
        if report.default_strategy is None or is_pairs_axs_54s_plus(found_default):
            report.default_strategy = found_default
        elif not is_pairs_axs_54s_plus(report.default_strategy):
            report.default_strategy = found_default
        return found_default
    if rec.get("event") == "top_up":
        return found_default
    if rec.get("event") != "hand_pnl":
        return found_default
    if _skip_fake_money_hand(rec):
        return found_default
    if _skip_day_restart_hand(rec, day_restart):
        return found_default

    report.hand_pnl_rows += 1
    report._hand_pnl_seq += 1
    log_seq = report._hand_pnl_seq
    raw = (
        rec.get("strategy")
        or rec.get("_resolved_strategy")
        or found_default
        or default_strategy
        or "unknown"
    )
    strat = normalize_strategy_for_stats(str(raw))
    if rec.get("_merged_accounts"):
        profit_chips = float(rec.get("profit_chips") or 0.0)
        profit_bb = float(rec.get("profit_bb") or 0.0)
    else:
        profit_chips, profit_bb = _sanitize_logged_hand_pnl(rec)

    row = _touch(report, strat)
    row.hands += 1
    row.profit_chips += profit_chips
    row.profit_bb += profit_bb
    prev = row.cumulative_bb[-1] if row.cumulative_bb else 0.0
    row.cumulative_bb.append(prev + profit_bb)
    # Sequential across merged account logs (table hand_number repeats per session).
    row.hand_numbers.append(row.hands)

    day = _touch_day(report, _day_key_from_record(rec))
    day.hands += 1
    day.profit_chips += profit_chips
    day.profit_bb += profit_bb
    day_prev = day.cumulative_bb[-1] if day.cumulative_bb else 0.0
    day.cumulative_bb.append(day_prev + profit_bb)
    day_ts = _parse_record_ts(rec)
    day.times.append(
        day_ts.astimezone(PNL_DAILY_TIMEZONE).strftime("%H:%M")
        if day_ts is not None
        else None
    )
    if rec.get("hero_saw_flop"):
        day.flop_hands += 1
    if abs(profit_bb) < 0.05:
        day.breakeven += 1
    elif profit_bb > 0:
        day.wins += 1
    else:
        day.losses += 1
    day_key = _day_key_from_record(rec)
    if rec.get("skip_daily_top_wins"):
        pass
    else:
        shot = rec.get("win_screenshot")
        qualifies = profit_bb > DAILY_BIG_HAND_MIN_BB and profit_chips > 0
        # Real big wins used to set dashboard_screenshot too; only hide
        # captures that are not a qualifying daily big hand.
        test_capture = bool(rec.get("dashboard_screenshot"))
        if shot and _screenshot_data_url(str(shot)) and (
            qualifies or test_capture
        ):
            hist = rec.get("hand_history")
            report.big_wins.append(
                BigWinHand(
                    day=day_key,
                    profit_bb=profit_bb,
                    profit_chips=profit_chips,
                    hand_max_pot=float(rec.get("hand_max_pot") or 0.0),
                    hand_number=rec.get("hand_number"),
                    hand_history=str(hist) if hist else None,
                    win_screenshot=str(shot),
                    log_seq=log_seq,
                    ts=rec.get("ts"),
                    dashboard_test_capture=test_capture,
                )
            )

    return found_default


HAND_MERGE_WINDOW_S = 8.0


def _hand_identity(rec: dict[str, Any]) -> tuple[str, float | None] | None:
    """What two accounts both know about a hand: its number and its pot."""
    number = rec.get("hand_number")
    if number is None:
        return None
    pot = rec.get("hand_max_pot")
    try:
        pot_key = round(float(pot), 2) if pot is not None else None
    except (TypeError, ValueError):
        pot_key = None
    return (str(number), pot_key)


def _merge_hand_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Fold one hand seen by several accounts into a single summed row."""
    base = dict(rows[0])
    keep: list[dict[str, Any]] = []
    seen_sources: set[str] = set()
    for rec in rows:
        source = str(rec.get("_source") or "")
        if source and source in seen_sources:
            continue
        if source:
            seen_sources.add(source)
        keep.append(rec)
    if len(keep) == 1:
        return base

    chips = 0.0
    bb_total = 0.0
    for rec in keep:
        part_chips, part_bb = _sanitize_logged_hand_pnl(rec)
        chips += part_chips
        bb_total += part_bb
    base["profit_chips"] = chips
    base["profit_bb"] = bb_total
    base["_merged_accounts"] = len(keep)

    stamps = [r["ts"] for r in keep if r.get("ts")]
    if stamps:
        base["ts"] = min(stamps)
    pots = [float(r["hand_max_pot"]) for r in keep if r.get("hand_max_pot") is not None]
    if pots:
        base["hand_max_pot"] = max(pots)
    invested = [
        float(r["hero_invested_chips"])
        for r in keep
        if r.get("hero_invested_chips") is not None
    ]
    if invested:
        base["hero_invested_chips"] = sum(invested)
    base["hero_saw_flop"] = any(bool(r.get("hero_saw_flop")) for r in keep)
    shots = [r["win_screenshot"] for r in keep if r.get("win_screenshot")]
    if shots:
        base["win_screenshot"] = shots[0]
    if any(r.get("dashboard_screenshot") for r in keep):
        base["dashboard_screenshot"] = True
    return base


def _fold_account_copies(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Collapse the same hand logged by two accounts, tolerating clock skew."""
    groups: list[list[dict[str, Any]]] = []
    by_key: dict[tuple[str, float | None], list[int]] = {}
    for rec in rows:
        key = _hand_identity(rec)
        when = _parse_record_ts(rec)
        target: int | None = None
        if key is not None and when is not None:
            for index in by_key.get(key, ()):
                other = _parse_record_ts(groups[index][0])
                if other is None:
                    continue
                if abs((when - other).total_seconds()) <= HAND_MERGE_WINDOW_S:
                    target = index
                    break
        if target is None:
            groups.append([rec])
            if key is not None:
                by_key.setdefault(key, []).append(len(groups) - 1)
            continue
        groups[target].append(rec)
    return [_merge_hand_rows(group) for group in groups]



def aggregate_strategy_pnl_paths(
    paths: list[Path],
    *,
    default_strategy: str | None = None,
    chip_usd_per_chip: float = 1.0,
) -> PnlReport:
    """Merge hand_pnl from every watch log (all tables / browsers)."""
    report = PnlReport(
        default_strategy=default_strategy,
        chip_usd_per_chip=chip_usd_per_chip,
    )
    resolved: list[str] = []
    restart_dir = _restart_dir_for_paths(paths)
    day_restart = load_day_restart(restart_dir) if restart_dir is not None else None

    collected: list[dict[str, Any]] = []
    for path in paths:
        if not path.is_file():
            continue
        resolved.append(str(path.resolve()).replace("\\", "/"))
        found_default: str | None = None
        file_records = list(iter_jsonl(path))
        _attach_hand_history_from_hand_end(file_records)
        for rec in file_records:
            if rec.get("event") == "hand_pnl":
                raw = rec.get("strategy") or found_default or default_strategy
                if raw:
                    rec["_resolved_strategy"] = normalize_strategy_for_stats(str(raw))
                rec["_source"] = str(rec.get("source") or path.name)
                collected.append(rec)
                continue
            found_default = _apply_hand_pnl_record(
                report,
                rec,
                found_default=found_default,
                default_strategy=default_strategy,
                day_restart=day_restart,
            )

    # Account logs are read file by file, so the merged stream must be
    # re-sorted before cumulative series and time axes are built.
    collected.sort(
        key=lambda r: (
            _parse_record_ts(r) is None,
            _parse_record_ts(r) or datetime.min.replace(tzinfo=timezone.utc),
        )
    )
    for rec in _fold_account_copies(collected):
        _apply_hand_pnl_record(
            report,
            rec,
            found_default=None,
            default_strategy=default_strategy,
            day_restart=day_restart,
        )

    report.source_paths = resolved
    report.source_path = " + ".join(resolved) if resolved else None
    if report.default_strategy is None and default_strategy:
        report.default_strategy = default_strategy
    return report


def aggregate_strategy_pnl(
    path: Path,
    *,
    default_strategy: str | None = None,
    chip_usd_per_chip: float = 1.0,
) -> PnlReport:
    return aggregate_strategy_pnl_paths(
        [path],
        default_strategy=default_strategy,
        chip_usd_per_chip=chip_usd_per_chip,
    )

# Log stem -> display name (the on-disk name predates the account rename).
ACCOUNT_DISPLAY_NAMES = {"robjungle": "robjungle2"}

ACCOUNT_RESTART_NAME = "account_chart_restart.json"


def account_restart_cut(runs_dir: Path) -> datetime:
    """When the per-account charts were zeroed. Created once, then reused."""
    path = runs_dir / ACCOUNT_RESTART_NAME
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            cut = datetime.fromisoformat(str(data["since"]).replace("Z", "+00:00"))
            if cut.tzinfo is None:
                cut = cut.replace(tzinfo=timezone.utc)
            return cut.astimezone(PNL_DAILY_TIMEZONE)
        except (OSError, KeyError, ValueError):
            pass
    cut = datetime.now(PNL_DAILY_TIMEZONE)
    path.write_text(json.dumps({"since": cut.isoformat()}, indent=2) + "\n", encoding="utf-8")
    return cut



def _account_name(path: Path) -> str | None:
    stem = path.stem
    if not stem.startswith("team_"):
        return None
    return ACCOUNT_DISPLAY_NAMES.get(stem[5:], stem[5:])


def account_breakdown(
    runs_dir: Path, *, chip_usd_per_chip: float = 1.0
) -> dict[str, Any]:
    """Per-account daily series, one entry per team_<account> log."""
    out: dict[str, Any] = {}
    for path in sorted(runs_dir.glob("team_*.jsonl")):
        name = _account_name(path)
        if not name or not path.is_file():
            continue
        report = aggregate_strategy_pnl_paths(
            [path], chip_usd_per_chip=chip_usd_per_chip
        )
        cut = account_restart_cut(runs_dir)
        cut_day = cut.date().isoformat()
        cut_clock = cut.strftime("%H:%M")
        days: list[dict[str, Any]] = []
        total = 0.0
        for day in report.sorted_daily():
            if day.date < cut_day:
                continue
            values = list(day.cumulative_bb)
            times = list(day.times)
            if day.date == cut_day:
                skip = next(
                    (i for i, t in enumerate(times) if t and t >= cut_clock),
                    len(times),
                )
                base = values[skip - 1] if skip else 0.0
                values = [v - base for v in values[skip:]]
                times = times[skip:]
            if not values:
                continue
            net = values[-1]
            total += net
            start, end = _day_time_window(times, day.date)
            days.append(
                {
                    "date": day.date,
                    "hands": len(values),
                    "profit_bb": round(net, 2),
                    "cumulative_bb": [round(x, 4) for x in values],
                    "times": times,
                    "time_start": start,
                    "time_end": end,
                }
            )
        out[name] = {
            "hands": report.hand_pnl_rows,
            "total_bb": round(total, 2),
            "days": days,
        }
    return dict(sorted(out.items()))
