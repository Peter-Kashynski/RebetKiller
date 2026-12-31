"""Restart the per-account charts from now; leave the main daily chart alone."""

from __future__ import annotations

import json
import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

PNL = Path("src/stats/strategy_pnl.py")
src = PNL.read_text(encoding="utf-8")

if "account_restart_cut" in src:
    raise SystemExit("already patched")

OLD = '''        days: list[dict[str, Any]] = []
        total = 0.0
        for day in report.sorted_daily():
            total += day.profit_bb
            start, end = _day_time_window(day.times, day.date)
            days.append(
                {
                    "date": day.date,
                    "hands": day.hands,
                    "profit_bb": round(day.profit_bb, 2),
                    "cumulative_bb": [round(x, 4) for x in day.cumulative_bb],
                    "times": day.times,
                    "time_start": start,
                    "time_end": end,
                }
            )
'''

NEW = '''        cut = account_restart_cut(runs_dir)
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
'''

if OLD not in src:
    raise SystemExit("account_breakdown body not found")

HELPERS = '''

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
    path.write_text(json.dumps({"since": cut.isoformat()}, indent=2) + "\\n", encoding="utf-8")
    return cut
'''

backup = PNL.with_suffix(".py.bak")
shutil.copy2(PNL, backup)

patched = src.replace(OLD, NEW, 1)
patched = patched.replace(
    'ACCOUNT_DISPLAY_NAMES = {"robjungle": "robjungle2"}',
    'ACCOUNT_DISPLAY_NAMES = {"robjungle": "robjungle2"}' + HELPERS,
    1,
)
PNL.write_text(patched, encoding="utf-8")

try:
    py_compile.compile(str(PNL), doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(backup, PNL)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

Path("runs/account_chart_restart.json").unlink(missing_ok=True)
print("cleared old cut, rebuild will stamp a fresh one")

proc = subprocess.run(
    [sys.executable, "tools/strategy_profitability.py", "--update-canvas"],
    capture_output=True, text=True,
)
if proc.returncode:
    print(proc.stderr[-1500:])
    raise SystemExit(proc.returncode)

cut = json.loads(Path("runs/account_chart_restart.json").read_text(encoding="utf-8"))
print(f"account charts now start at: {cut['since']}")

data = json.loads(Path("runs/strategy_pnl_dashboard.json").read_text(encoding="utf-8"))
print(f"main daily rows kept: {len(data.get('daily') or [])}")
for name, acct in (data.get("accounts") or {}).items():
    print(f"  {name}: {acct['hands']} hands since cut, {acct['total_bb']:+.1f} bb")

proc = subprocess.run([sys.executable, "tools/dashboard.py"], capture_output=True, text=True)
if proc.returncode:
    print(proc.stderr[-1500:])
    raise SystemExit(proc.returncode)
print("page rebuilt")
