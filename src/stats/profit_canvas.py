"""Embed P&L aggregates into strategy-profitability.canvas.tsx."""

from __future__ import annotations

import json
import re
from pathlib import Path

from datetime import datetime, timezone

from src.config import ROOT
from src.stats.strategy_pnl import aggregate_strategy_pnl_paths, discover_watch_logs

DATA_START = "// GENERATED_PNL_DATA_START"
DATA_END = "// GENERATED_PNL_DATA_END"
LIVE_START = "// GENERATED_PNL_LIVE_START"
LIVE_END = "// GENERATED_PNL_LIVE_END"

DASHBOARD_JSON_NAME = "strategy_pnl_dashboard.json"


def canvas_sidecar_path(canvas_path: Path) -> Path:
    return canvas_path.with_name(
        canvas_path.name.replace(".canvas.tsx", ".canvas.data.json")
    )


def _dashboard_payload(report) -> dict:
    payload = report.to_dict()
    payload["dashboard_updated_at"] = datetime.now(timezone.utc).isoformat()
    return payload


def dashboard_json_path(*, runs_dir: Path | None = None) -> Path:
    root_runs = runs_dir or (ROOT / "runs")
    return root_runs / DASHBOARD_JSON_NAME


def write_canvas_sidecar(
    report,
    *,
    canvas_path: Path | None = None,
) -> Path:
    """Push latest aggregates into the canvas `.canvas.data.json` sidecar."""
    target = canvas_path or default_profit_canvas_path()
    sidecar = canvas_sidecar_path(target)
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    payload = _dashboard_payload(report)
    existing: dict = {}
    if sidecar.is_file():
        try:
            existing = json.loads(sidecar.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            existing = {}
    existing["pnlDashboard"] = payload
    existing["pnlReloadTick"] = int(datetime.now(timezone.utc).timestamp() * 1000)
    sidecar.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    return sidecar


def update_canvas_live_snapshot(
    canvas_path: Path, report, *, quiet: bool = True
) -> bool:
    """Patch STRATEGY_PNL_LIVE only (smaller than full embed; for manual reload)."""
    if not canvas_path.is_file():
        if not quiet:
            print(f"Canvas not found: {canvas_path}", file=__import__("sys").stderr)
        return False
    payload = json.dumps(_dashboard_payload(report), indent=2)
    text = canvas_path.read_text(encoding="utf-8")
    pattern = re.compile(
        re.escape(LIVE_START) + r".*?" + re.escape(LIVE_END),
        re.DOTALL,
    )
    if not pattern.search(text):
        if not quiet:
            print(
                f"Canvas missing {LIVE_START} … {LIVE_END} markers; skip live refresh.",
                file=__import__("sys").stderr,
            )
        return False

    def _inject(_match: re.Match[str]) -> str:
        return (
            f"{LIVE_START}\nexport const STRATEGY_PNL_LIVE = {payload} as const;\n"
            f"{LIVE_END}"
        )

    canvas_path.write_text(pattern.sub(_inject, text), encoding="utf-8")
    return True


def write_dashboard_json(
    report,
    *,
    runs_dir: Path | None = None,
    canvas_path: Path | None = None,
    write_sidecar: bool = False,
    update_live_snapshot: bool = False,
    quiet: bool = True,
) -> Path:
    """Lightweight snapshot for canvas reload (does not rewrite main embed)."""
    path = dashboard_json_path(runs_dir=runs_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = _dashboard_payload(report)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    if write_sidecar:
        write_canvas_sidecar(report, canvas_path=canvas_path)
    if update_live_snapshot:
        target = canvas_path or default_profit_canvas_path()
        update_canvas_live_snapshot(target, report, quiet=quiet)
    return path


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


def refresh_profit_dashboard_from_runs(
    *,
    runs_dir: Path | None = None,
    canvas_path: Path | None = None,
    chip_usd_per_chip: float = 1.0,
    quiet: bool = True,
    update_canvas_embed: bool = False,
    update_live_snapshot: bool = False,
    write_sidecar: bool = False,
) -> bool:
    """Re-read dom_watch*.jsonl; always write runs/strategy_pnl_dashboard.json."""
    root_runs = runs_dir or (ROOT / "runs")
    paths = discover_watch_logs(root_runs)
    if not paths:
        return False
    report = aggregate_strategy_pnl_paths(
        paths, chip_usd_per_chip=chip_usd_per_chip
    )
    target = canvas_path or default_profit_canvas_path()
    write_dashboard_json(
        report,
        runs_dir=root_runs,
        canvas_path=target,
        write_sidecar=write_sidecar,
        update_live_snapshot=update_live_snapshot,
        quiet=quiet,
    )
    if not update_canvas_embed:
        return True
    return update_canvas_embed(target, report, quiet=quiet)


def refresh_profit_canvas_from_runs(
    *,
    runs_dir: Path | None = None,
    canvas_path: Path | None = None,
    chip_usd_per_chip: float = 1.0,
    quiet: bool = True,
) -> bool:
    """Patch embedded canvas data (use sparingly — remounts open canvas tabs)."""
    return refresh_profit_dashboard_from_runs(
        runs_dir=runs_dir,
        canvas_path=canvas_path,
        chip_usd_per_chip=chip_usd_per_chip,
        quiet=quiet,
        update_canvas_embed=True,
    )