"""Latest hand_pnl timestamp per account log, in US Eastern."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from zoneinfo import ZoneInfo

    TZ = ZoneInfo("America/New_York")
except Exception:
    TZ = timezone(timedelta(hours=-5))

runs = Path("runs")
for path in sorted(runs.glob("team_*.jsonl")):
    size = path.stat().st_size
    with path.open("rb") as fh:
        fh.seek(max(0, size - 300_000))
        chunk = fh.read().decode("utf-8", errors="ignore")
    last_ts = None
    for line in chunk.splitlines():
        if '"hand_pnl"' not in line:
            continue
        try:
            rec = json.loads(line)
        except Exception:
            continue
        if rec.get("event") == "hand_pnl" and rec.get("ts"):
            last_ts = rec["ts"]
    if last_ts is None:
        print(f"{path.name:28} no hand_pnl in tail")
        continue
    when = datetime.fromisoformat(str(last_ts).replace("Z", "+00:00"))
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    local = when.astimezone(TZ)
    print(f"{path.name:28} {local.strftime('%Y-%m-%d %H:%M ET')}  (utc {last_ts})")
