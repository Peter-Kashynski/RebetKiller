"""Save table screenshots for winning hands (showdown / win overlay)."""

from __future__ import annotations

import re
import time
from pathlib import Path

from src.config import ROOT
from src.dom.rebet_reader import RebetDomReader

# Brief pause so ReBet can show showdown / pot-to-hero animation before capture.
WIN_SCREENSHOT_DELAY_S = 0.65


def _safe_slug(text: str) -> str:
    return re.sub(r"[^\w.\-]+", "_", text)[:80]


def capture_win_screenshot(
    reader: RebetDomReader,
    *,
    log_path: Path | None,
    hand_number: int | None,
    ts: str,
) -> str | None:
    """PNG via CDP; returns project-relative posix path or None on failure."""
    time.sleep(WIN_SCREENSHOT_DELAY_S)
    png = reader.capture_page_png()
    if not png:
        return None
    stem = log_path.stem if log_path else "session"
    out_dir = ROOT / "runs" / "hand_shots" / _safe_slug(stem)
    out_dir.mkdir(parents=True, exist_ok=True)
    ts_slug = _safe_slug(ts.replace(":", "-"))
    hn = hand_number if hand_number is not None else 0
    path = out_dir / f"hand_{hn}_{ts_slug}.png"
    path.write_bytes(png)
    return path.relative_to(ROOT).as_posix()