import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from src.config import ROOT
from src.stats.strategy_pnl import account_breakdown

t0 = time.time()
accts = account_breakdown(ROOT / "runs")
print(f"account_breakdown took {time.time() - t0:.1f}s, {len(accts)} accounts")
for name, acct in accts.items():
    days = acct.get("days") or []
    last = days[-1] if days else None
    print(f"  {name}: hands={acct.get('hands')} last={last and (last['date'], last['hands'], last['time_end'], last['profit_bb'])}")

src = Path("src/stats/strategy_pnl.py").read_text(encoding="utf-8")
print("fold indexed:", "by_key" in src)
