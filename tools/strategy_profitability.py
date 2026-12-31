#!/usr/bin/env python3
"""Summarize strategy profit in BB from JSONL logs; optional canvas refresh."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.stats.profit_canvas import (
    default_profit_canvas_path,
    refresh_strategy_profitability_canvas,
    write_dashboard_json,
)
from src.stats.strategy_pnl import (
    account_breakdown,
    aggregate_strategy_pnl_paths,
    discover_watch_logs,
)

CANVAS_DEFAULT = default_profit_canvas_path()


def _print_report(report) -> None:
    if report.hand_pnl_rows == 0:
        print(
            "No hand_pnl rows in this log yet. "
            "Restart the bot with an updated build so each hand_end logs P&L.",
            file=sys.stderr,
        )
    for name, row in sorted(report.strategies.items()):
        bb100 = row.bb_per_100
        bb100_s = f"{bb100:+.2f}" if bb100 is not None else "—"
        print(
            f"{name:16}  hands={row.hands:4}  "
            f"Σ={row.profit_bb:+.2f} bb  bb/100={bb100_s}"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Strategy profit summary (big blinds) from --log JSONL."
    )
    parser.add_argument(
        "log",
        type=Path,
        nargs="*",
        help=(
            "JSONL watch log path(s). Default: all runs/dom_watch*.jsonl "
            "(Brave + Chrome combined)."
        ),
    )
    parser.add_argument(
        "--default-strategy",
        help="Strategy name when older logs lack session_start / hand_pnl.strategy",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        help="Write machine-readable summary JSON",
    )
    parser.add_argument(
        "--update-canvas",
        action="store_true",
        help="Refresh strategy-profitability.canvas.tsx embedded data (quiet on success)",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print log merge list and BB summary (default without --update-canvas)",
    )
    parser.add_argument(
        "--canvas",
        type=Path,
        default=CANVAS_DEFAULT,
        help="Canvas path (default: workspace canvases/strategy-profitability.canvas.tsx)",
    )
    parser.add_argument(
        "--chip-usd",
        type=float,
        default=1.0,
        help="USD per table chip for $ column on daily calendar (default: 1.0)",
    )
    args = parser.parse_args(argv)
    paths: list[Path] = list(args.log) if args.log else discover_watch_logs(ROOT / "runs")
    if not paths:
        print(
            "No logs found. Pass paths or create runs/dom_watch*.jsonl via --log.",
            file=sys.stderr,
        )
        return 1
    missing = [p for p in paths if not p.is_file()]
    if missing:
        for p in missing:
            print(f"Not found: {p}", file=sys.stderr)
        return 1

    show_summary = args.verbose or not args.update_canvas

    if show_summary and len(paths) > 1:
        print(f"Combining {len(paths)} account log(s):", file=sys.stderr)
        for p in paths:
            print(f"  {p}", file=sys.stderr)

    report = aggregate_strategy_pnl_paths(
        paths,
        default_strategy=args.default_strategy,
        chip_usd_per_chip=args.chip_usd,
    )
    report.accounts = account_breakdown(
        ROOT / "runs", chip_usd_per_chip=args.chip_usd
    )
    if show_summary:
        _print_report(report)

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(report.to_dict(), indent=2) + "\n", encoding="utf-8"
        )
        print(f"Wrote {args.json_out.resolve()}")

    write_dashboard_json(report, write_sidecar=True)

    if args.update_canvas:
        if refresh_strategy_profitability_canvas(
            report, canvas_path=args.canvas, quiet=not args.verbose
        ):
            if args.verbose:
                print(f"Updated canvas: {args.canvas.resolve()}")
        elif args.verbose:
            print(f"Canvas not updated: {args.canvas}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())