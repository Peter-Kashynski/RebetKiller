#!/usr/bin/env python3
"""Remove all hands from the profitability canvas 'Hands won over 50 bb' gallery."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.stats.profit_canvas import write_dashboard_json
from src.stats.strategy_pnl import (
    DAILY_BIG_HAND_MIN_BB,
    aggregate_strategy_pnl_paths,
    discover_watch_logs,
)


def _qualifies_for_top_wins(rec: dict) -> bool:
    if rec.get("event") != "hand_pnl":
        return False
    if rec.get("skip_daily_top_wins"):
        return False
    bb = float(rec.get("profit_bb") or 0.0)
    if bb <= DAILY_BIG_HAND_MIN_BB and not rec.get("dashboard_screenshot"):
        return False
    return bb > DAILY_BIG_HAND_MIN_BB or bool(rec.get("dashboard_screenshot"))


def _should_hide(rec: dict, *, missing_screenshot_only: bool) -> bool:
    if not _qualifies_for_top_wins(rec):
        return False
    if missing_screenshot_only and rec.get("win_screenshot"):
        return False
    return True


def scrub_log(
    path: Path, *, dry_run: bool, missing_screenshot_only: bool = False
) -> int:
    if not path.is_file():
        return 0
    out_lines: list[str] = []
    changed = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            out_lines.append(line)
            continue
        if _should_hide(rec, missing_screenshot_only=missing_screenshot_only):
            rec["skip_daily_top_wins"] = True
            rec.pop("win_screenshot", None)
            rec.pop("dashboard_screenshot", None)
            changed += 1
            out_lines.append(json.dumps(rec, ensure_ascii=False))
        else:
            out_lines.append(line)
    if changed and not dry_run:
        path.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print how many rows would be hidden without writing",
    )
    parser.add_argument(
        "--no-canvas",
        action="store_true",
        help="Skip refreshing strategy-profitability.canvas.tsx",
    )
    parser.add_argument(
        "--missing-screenshot-only",
        action="store_true",
        help="Hide only 50+ bb / test rows with no win_screenshot path",
    )
    args = parser.parse_args()
    paths = discover_watch_logs(ROOT / "runs")
    if not paths:
        print("No runs/dom_watch*.jsonl logs found.", file=sys.stderr)
        return 1
    total = 0
    for path in paths:
        n = scrub_log(
            path,
            dry_run=args.dry_run,
            missing_screenshot_only=args.missing_screenshot_only,
        )
        total += n
        if n:
            label = "would hide" if args.dry_run else "hid"
            print(f"{label} {n} hand(s) in {path.name}")
    if total == 0:
        print("No gallery hands to clear (none over 50 bb / test captures).")
        return 0
    if args.dry_run:
        print(f"Dry run: {total} hand(s) total.")
        return 0
    if not args.no_canvas:
        report = aggregate_strategy_pnl_paths(paths)
        json_path = write_dashboard_json(report, write_sidecar=True)
        print(f"Dashboard JSON updated: {json_path} (click Reload on the canvas).")
    label = (
        "without screenshots"
        if args.missing_screenshot_only
        else "from 'Hands won over 50 bb'"
    )
    print(f"Cleared {total} hand(s) {label}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())