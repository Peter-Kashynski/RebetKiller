import json
from pathlib import Path

d = json.loads(Path("runs/strategy_pnl_dashboard.json").read_text(encoding="utf-8"))
for row in d["daily"]:
    print(row["date"], "| time_start", row["time_start"], "| time_end", row["time_end"], "| hands", row["hands"])
