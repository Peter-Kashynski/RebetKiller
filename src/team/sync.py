"""Cross-process hand exchange between the two team bots."""

from __future__ import annotations

import json
import time
from pathlib import Path

from src.config import ROOT

_DIR = ROOT / "runs" / "team"
MAX_AGE_S = 30.0


def publish(account: str, cards: list[str]) -> None:
    """Record hero's hole cards so the partner can rank against them."""
    if not account or len(cards) < 2:
        return
    try:
        _DIR.mkdir(parents=True, exist_ok=True)
        (_DIR / f"{account}.json").write_text(
            json.dumps({"ts": time.time(), "cards": [str(c) for c in cards[:2]]}),
            encoding="utf-8",
        )
    except OSError:
        pass


def clear(account: str) -> None:
    """Drop hero's file at hand start so old cards never bleed in."""
    if not account:
        return
    try:
        (_DIR / f"{account}.json").unlink(missing_ok=True)
    except OSError:
        pass


def read_peer(account: str) -> list[str] | None:
    """Partner's hole cards if the file is fresh, else None."""
    if not account:
        return None
    path = _DIR / f"{account}.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    try:
        if time.time() - float(data.get("ts", 0.0)) > MAX_AGE_S:
            return None
    except (TypeError, ValueError):
        return None
    cards = data.get("cards")
    if not isinstance(cards, list) or len(cards) < 2:
        return None
    return [str(c) for c in cards[:2]]