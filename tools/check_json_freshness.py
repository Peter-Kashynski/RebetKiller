import json
from pathlib import Path

data = json.loads(Path("runs/strategy_pnl_dashboard.json").read_text(encoding="utf-8"))
print("json built at:", data.get("dashboard_updated_at"))
for name, acct in (data.get("accounts") or {}).items():
    days = acct.get("days") or []
    if not days:
        print(f"  {name}: no days")
        continue
    last = days[-1]
    print(f"  {name}: {last['date']} hands={last['hands']} end={last['time_end']} net={last['profit_bb']}")
cut = Path("runs/account_chart_restart.json")
print("account cut:", cut.read_text(encoding="utf-8").strip() if cut.is_file() else "none")
