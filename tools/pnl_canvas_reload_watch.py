#!/usr/bin/env python3
"""Handle Profit canvas Reload clicks when src.main is not running."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.stats.profit_canvas import poll_canvas_pnl_reload_loop


def main() -> int:
    print(
        "Watching for Reload clicks (HTTP POST + sidecar + runs request file). "
        "Ctrl+C to stop.",
        file=sys.stderr,
    )
    try:
        poll_canvas_pnl_reload_loop()
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())