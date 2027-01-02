import json
from pathlib import Path

d = json.loads(Path("runs/strategy_pnl_dashboard.json").read_text(encoding="utf-8"))
print("row keys:", list(d["daily"][0].keys()))
for row in d["daily"]:
    print(
        row.get("date"),
        "| hands", row.get("hands"),
        "| times", len(row.get("times") or []),
        "| time_start", row.get("time_start"),
        "| cum", row.get("cumulative_bb"),
    )
