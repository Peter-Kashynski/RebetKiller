#!/usr/bin/env python3
"""Archive dom_watch JSONL logs and start profit tracking from a clean slate."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.stats.profit_canvas import refresh_profit_dashboard_from_runs
from src.stats.strategy_pnl import discover_watch_logs

_DEFAULT_LOG_NAMES = (
    "dom_watch.jsonl",
    "dom_watch_brave.jsonl",
    "dom_watch_brave_private.jsonl",
    "dom_watch_vivaldi.jsonl",
    "dom_watch_edge.jsonl",
)


def reset_profit_logs(
    *,
    runs_dir: Path,
    dry_run: bool = False,
) -> Path | None:
    runs_dir.mkdir(parents=True, exist_ok=True)
    paths = discover_watch_logs(runs_dir)
    if not paths:
        paths = [runs_dir / name for name in _DEFAULT_LOG_NAMES if (runs_dir / name).is_file()]
    existing = [p for p in paths if p.is_file()]
    if not existing and not dry_run:
        marker = runs_dir / "pnl_tracking_started_at.json"
        marker.write_text(
            json.dumps(
                {
                    "started_at": datetime.now(timezone.utc).isoformat(),
                    "note": "fresh_start_no_prior_logs",
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        return None

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    archive_dir = runs_dir / "archive" / f"pnl_reset_{stamp}"
    if dry_run:
        print(f"Would archive {len(existing)} log(s) to {archive_dir}")
        for p in existing:
            print(f"  {p.name}")
        return archive_dir

    archive_dir.mkdir(parents=True, exist_ok=True)
    started = datetime.now(timezone.utc).isoformat()
    marker_line = json.dumps({"event": "pnl_reset", "ts": started}) + "\n"
    for path in existing:
        dest = archive_dir / path.name
        shutil.copy2(path, dest)
        try:
            path.write_text(marker_line, encoding="utf-8")
        except OSError as err:
            print(
                f"Could not truncate {path.name} ({err}). "
                "Stop rb/rc bots and run reset again.",
                file=sys.stderr,
            )
            return None
        print(f"Archived copy → {dest}; truncated {path.name}")

    (runs_dir / "pnl_tracking_started_at.json").write_text(
        json.dumps(
            {
                "started_at": started,
                "archive_dir": str(archive_dir),
                "archived_logs": [p.name for p in existing],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return archive_dir


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be archived without writing",
    )
    parser.add_argument(
        "--no-canvas",
        action="store_true",
        help="Skip refreshing strategy-profitability canvas",
    )
    args = parser.parse_args()
    runs = ROOT / "runs"
    archive = reset_profit_logs(runs_dir=runs, dry_run=args.dry_run)
    if args.dry_run:
        return 0
    if archive is not None:
        print(f"Archive folder: {archive}")
    print("Profit tracking starts with the next logged hands (restart bots if they are running).")
    if not args.no_canvas:
        refresh_profit_dashboard_from_runs(
            quiet=False,
            patch_canvas_embed=True,
            update_live_snapshot=True,
            write_sidecar=True,
        )
        print("Profit canvas refreshed (click Reload on the canvas if needed).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())