"""Check why the accounts payload is empty, and repair the wiring if missing."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

data = json.loads(Path("runs/strategy_pnl_dashboard.json").read_text(encoding="utf-8"))
print(f"json top keys: {sorted(data)}")
accts = data.get("accounts")
print(f"accounts value: {type(accts).__name__} len={len(accts) if accts else 0}")
if accts:
    for name, a in accts.items():
        print(f"  {name}: hands={a.get('hands')} days={len(a.get('days') or [])}")

restart = Path("runs/account_chart_restart.json")
print(f"restart file: {restart.read_text(encoding='utf-8').strip() if restart.is_file() else 'MISSING'}")

pnl = Path("src/stats/strategy_pnl.py").read_text(encoding="utf-8")
tool = Path("tools/strategy_profitability.py").read_text(encoding="utf-8")
print(f"account_breakdown in strategy_pnl: {'def account_breakdown' in pnl}")
print(f"'accounts' key in to_dict: {'\"accounts\": self.accounts' in pnl}")
print(f"account_breakdown imported in tool: {'account_breakdown' in tool}")
print(f"report.accounts assigned in tool: {'report.accounts =' in tool}")

if "report.accounts =" not in tool and "def account_breakdown" in pnl:
    if "account_breakdown" not in tool:
        tool = tool.replace(
            "from src.stats.strategy_pnl import (\n    aggregate_strategy_pnl_paths,",
            "from src.stats.strategy_pnl import (\n    account_breakdown,\n    aggregate_strategy_pnl_paths,",
            1,
        )
    tool = tool.replace(
        "        chip_usd_per_chip=args.chip_usd,\n    )\n",
        "        chip_usd_per_chip=args.chip_usd,\n    )\n"
        "    report.accounts = account_breakdown(\n"
        "        ROOT / \"runs\", chip_usd_per_chip=args.chip_usd\n"
        "    )\n",
        1,
    )
    Path("tools/strategy_profitability.py").write_text(tool, encoding="utf-8")
    print("repaired: report.accounts wired into the tool")

print("rebuilding data ...")
proc = subprocess.run(
    [sys.executable, "tools/strategy_profitability.py", "--update-canvas"],
    capture_output=True, text=True,
)
if proc.returncode:
    print(proc.stderr[-1500:])
    raise SystemExit(proc.returncode)

data = json.loads(Path("runs/strategy_pnl_dashboard.json").read_text(encoding="utf-8"))
accts = data.get("accounts") or {}
print(f"after rebuild: {list(accts)}")
for name, a in accts.items():
    print(f"  {name}: hands={a.get('hands')} days={len(a.get('days') or [])}")

proc = subprocess.run([sys.executable, "tools/dashboard.py"], capture_output=True, text=True)
if proc.returncode:
    print(proc.stderr[-1200:])
    raise SystemExit(proc.returncode)

page = Path("runs/dashboard.html").read_text(encoding="utf-8")
print(f"acc divs: {page.count(chr(99) + 'lass=\"acc\"')}")
print(f"acc cards: {page.count('acc-card')}")
print(f"placeholders: {page.count('no hands yet')}")
