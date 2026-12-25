"""Embed P&L aggregates into strategy-profitability.canvas.tsx."""

from __future__ import annotations

import json
import re
from pathlib import Path

from src.config import ROOT
from src.stats.strategy_pnl import aggregate_strategy_pnl_paths, discover_watch_logs

DATA_START = "// GENERATED_PNL_DATA_START"
DATA_END = "// GENERATED_PNL_DATA_END"


def default_profit_canvas_path() -> Path:
    slug = "c-Users-glitter8831-OneDrive-Desktop-Projects-RebetKiller"
    return (
        Path.home()
        / ".cursor"
        / "projects"
        / slug
        / "canvases"
        / "strategy-profitability.canvas.tsx"
    )


def update_canvas_embed(
    canvas_path: Path, report, *, quiet: bool = True
) -> bool:
    if not canvas_path.is_file():
        if not quiet:
            print(f"Canvas not found: {canvas_path}", file=__import__("sys").stderr)
        return False
    payload = json.dumps(report.to_dict(), indent=2)
    text = canvas_path.read_text(encoding="utf-8")
    pattern = re.compile(
        re.escape(DATA_START) + r".*?" + re.escape(DATA_END),
        re.DOTALL,
    )
    if not pattern.search(text):
        if not quiet:
            print(
                f"Canvas missing {DATA_START} … {DATA_END} markers; skip refresh.",
                file=__import__("sys").stderr,
            )
        return False

    def _inject(_match: re.Match[str]) -> str:
        return (
            f"{DATA_START}\nexport const STRATEGY_PNL_DATA = {payload} as const;\n"
            f"{DATA_END}"
        )

    canvas_path.write_text(pattern.sub(_inject, text), encoding="utf-8")
    return True


def refresh_profit_canvas_from_runs(
    *,
    runs_dir: Path | None = None,
    canvas_path: Path | None = None,
    chip_usd_per_chip: float = 1.0,
    quiet: bool = True,
) -> bool:
    """Re-read all dom_watch*.jsonl logs and patch the profitability canvas."""
    root_runs = runs_dir or (ROOT / "runs")
    paths = discover_watch_logs(root_runs)
    if not paths:
        return False
    report = aggregate_strategy_pnl_paths(
        paths, chip_usd_per_chip=chip_usd_per_chip
    )
    target = canvas_path or default_profit_canvas_path()
    return update_canvas_embed(target, report, quiet=quiet)