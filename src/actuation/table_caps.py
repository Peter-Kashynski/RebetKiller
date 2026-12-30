"""Remembered max buy-in per ReBet table, so a restart does not re-guess."""

from __future__ import annotations

import json
import re
from pathlib import Path

from src.config import ROOT

_TABLE_ID = re.compile(r"/poker-v2/([0-9a-fA-F-]{8,})")


def table_key_from_url(url: str | None) -> str | None:
    """Stable table id from a ReBet URL, or None when the tab is not a table."""
    if not url or not isinstance(url, str):
        return None
    match = _TABLE_ID.search(url)
    if match:
        return match.group(1).lower()
    return None


class TableCapStore:
    """table id -> max buy-in. Only the sit dialog ever writes here."""

    def __init__(self, path: Path) -> None:
        self.path = path

    @classmethod
    def default(cls) -> TableCapStore:
        return cls(ROOT / "runs" / "table_caps.json")

    def _read(self) -> dict[str, float]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        out: dict[str, float] = {}
        for key, value in data.items():
            try:
                out[str(key)] = float(value)
            except (TypeError, ValueError):
                continue
        return out

    def get(self, key: str | None) -> float | None:
        if not key:
            return None
        value = self._read().get(key)
        if value is None or value <= 0:
            return None
        return value

    def set(self, key: str | None, cap: float) -> None:
        if not key or cap <= 0:
            return
        data = self._read()
        if data.get(key) == float(cap):
            return
        data[key] = float(cap)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(data, indent=2, sort_keys=True), encoding="utf-8"
        )
