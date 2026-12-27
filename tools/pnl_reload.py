#!/usr/bin/env python3
"""Re-aggregate dom_watch*.jsonl and refresh the profit canvas (one-shot Reload)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.stats.profit_canvas import refresh_profit_dashboard_from_runs


def main() -> int:
    ok = refresh_profit_dashboard_from_runs(
        quiet=False,
        patch_canvas_embed=True,
        update_live_snapshot=True,
        write_sidecar=True,
    )
    if not ok:
        print("No dom_watch*.jsonl logs found under runs/.", file=sys.stderr)
        return 1
    print("Profit canvas + dashboard JSON updated.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())