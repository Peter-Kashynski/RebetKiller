"""Cross-process hand exchange between the two team bots."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from src.config import ROOT

_DIR = ROOT / "runs" / "team"
MAX_AGE_S = 8.0


def _write(account: str, cards: list[str]) -> None:
    """Atomic write; an empty list means dealt with cards still unknown."""
    path = _DIR / f"{account}.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps({"ts": time.time(), "cards": cards}),
        encoding="utf-8",
    )
    os.replace(tmp, path)


def publish(account: str, cards: list[str]) -> None:
    """Record hero's hole cards so the partner can rank against them."""
    if not account or len(cards) < 2:
        return
    try:
        _DIR.mkdir(parents=True, exist_ok=True)
        _write(account, [str(c) for c in cards[:2]])
    except OSError:
        pass


def clear(account: str) -> None:
    """Mark the new hand with cards pending; never leave the file missing."""
    if not account:
        return
    try:
        _write(account, [])
    except OSError:
        pass


def read_peer_state(account: str) -> tuple[str, list[str] | None]:
    """("absent"|"pending"|"ready", cards). Pending = dealt, cards not parsed."""
    if not account:
        return "absent", None
    path = _DIR / f"{account}.json"
    if not path.is_file():
        return "absent", None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "pending", None
    try:
        if time.time() - float(data.get("ts", 0.0)) > MAX_AGE_S:
            return "absent", None
    except (TypeError, ValueError):
        return "absent", None
    cards = data.get("cards")
    if not isinstance(cards, list) or len(cards) < 2:
        return "pending", None
    return "ready", [str(c) for c in cards[:2]]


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