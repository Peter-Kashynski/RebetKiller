import json
from pathlib import Path

target = 38.5
for path in sorted(Path("runs").glob("team_*.jsonl")):
    with path.open(encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            if '"hand_pnl"' not in line:
                continue
            try:
                rec = json.loads(line)
            except Exception:
                continue
            if rec.get("event") != "hand_pnl":
                continue
            bb = rec.get("profit_bb") or 0
            if abs(bb - target) < 0.6:
                print(f"{path.name}: ts={rec.get('ts')} bb={bb} chips={rec.get('profit_chips')} hand={rec.get('hand_number')}")
