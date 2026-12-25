"""One-shot: capture the next winning hand screenshot for the profitability dashboard."""

from __future__ import annotations

from pathlib import Path

from src.config import ROOT

_FLAG = ROOT / "runs" / "capture_next_win.flag"


def capture_next_win_flag_path() -> Path:
    return _FLAG


def arm_capture_next_win() -> Path:
    """Arm one screenshot on the next winning hand (any size)."""
    _FLAG.parent.mkdir(parents=True, exist_ok=True)
    _FLAG.write_text("armed\n", encoding="utf-8")
    return _FLAG


def capture_next_win_armed() -> bool:
    return _FLAG.is_file()


def consume_capture_next_win_flag() -> bool:
    if not _FLAG.is_file():
        return False
    try:
        _FLAG.unlink()
    except OSError:
        return False
    return True