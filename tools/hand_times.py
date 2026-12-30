"""Print the P&L timestamp for specific positional hand indexes."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

CUTOFF = datetime(2026, 12, 30, 1, 0, tzinfo=timezone.utc)


def main(argv: list[str]) -> int:
    path = Path(argv[1])
    wants = {int(x) for x in argv[2:]}
    idx = 0
    stamps: dict[int, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if rec.get("event") == "hand_start":
            idx += 1
        if idx in wants and rec.get("event") == "hand_pnl" and rec.get("ts"):
            stamps.setdefault(idx, rec["ts"])

    for want in sorted(wants):
        ts = stamps.get(want)
        if ts is None:
            print(f"hand {want:>4} | no timestamp")
            continue
        when = datetime.fromisoformat(ts)
        local = when.astimezone(timezone(timedelta(hours=-5)))
        flag = "AFTER 8PM" if when >= CUTOFF else ""
        print(f"hand {want:>4} | {when.isoformat()} UTC | {local:%Y-%m-%d %H:%M:%S} local {flag}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
