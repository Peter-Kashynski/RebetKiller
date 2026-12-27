"""One-shot: capture the next showdown hand for the profitability dashboard."""

from __future__ import annotations

import json
from pathlib import Path

from src.config import ROOT

_FLAG = ROOT / "runs" / "capture_next_showdown.flag"


def capture_next_showdown_flag_path() -> Path:
    return _FLAG


def _rewrite_hand_pnl_rows(predicate, mutate) -> int:
    from src.stats.strategy_pnl import discover_watch_logs

    changed = 0
    for path in discover_watch_logs(ROOT / "runs"):
        if not path.is_file():
            continue
        out_lines: list[str] = []
        file_changed = 0
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                out_lines.append(line)
                continue
            if rec.get("event") == "hand_pnl" and predicate(rec):
                mutate(rec)
                file_changed += 1
                out_lines.append(json.dumps(rec, ensure_ascii=False))
            else:
                out_lines.append(line)
        if file_changed:
            path.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
            changed += file_changed
    return changed


def clear_prior_dashboard_test_captures() -> int:
    """Hide prior dashboard test rows in watch logs (gallery replaces old test shot)."""

    def _hide(rec: dict) -> None:
        rec["skip_daily_top_wins"] = True
        rec.pop("win_screenshot", None)
        rec.pop("dashboard_screenshot", None)

    return _rewrite_hand_pnl_rows(
        lambda rec: bool(rec.get("dashboard_screenshot")),
        _hide,
    )


def hide_current_gallery_screenshots() -> int:
    """Drop every current gallery screenshot so the next test capture stands alone."""

    def _hide(rec: dict) -> None:
        rec["skip_daily_top_wins"] = True

    return _rewrite_hand_pnl_rows(
        lambda rec: bool(rec.get("win_screenshot") or rec.get("dashboard_screenshot")),
        _hide,
    )


def arm_capture_next_showdown(*, replace_prior_test: bool = False) -> Path:
    """Arm one screenshot on river showdown (full board, two hands face-up)."""
    if replace_prior_test:
        clear_prior_dashboard_test_captures()
    _FLAG.parent.mkdir(parents=True, exist_ok=True)
    _FLAG.write_text("armed\n", encoding="utf-8")
    return _FLAG


def capture_next_showdown_armed() -> bool:
    return _FLAG.is_file()


def consume_capture_next_showdown_flag() -> bool:
    if not _FLAG.is_file():
        return False
    try:
        _FLAG.unlink()
    except OSError:
        return False
    return True