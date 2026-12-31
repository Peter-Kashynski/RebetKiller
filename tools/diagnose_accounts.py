"""Call account_breakdown directly; make dashboard fall back to it."""

from __future__ import annotations

import json
import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))

from src.config import ROOT
from src.stats.strategy_pnl import account_breakdown

runs = ROOT / "runs"
print("team logs:", [p.name for p in sorted(runs.glob("team_*.jsonl"))])

accts = account_breakdown(runs)
print(f"direct account_breakdown: {len(accts)} accounts")
for name, a in accts.items():
    print(f"  {name}: hands={a.get('hands')} days={len(a.get('days') or [])}")

data = json.loads((runs / "strategy_pnl_dashboard.json").read_text(encoding="utf-8"))
print(f"json accounts: {len(data.get('accounts') or {})}")

DASH = Path("tools/dashboard.py")
src = DASH.read_text(encoding="utf-8")

if "account_breakdown" not in src:
    anchor = '    account_html = account_block(data.get("accounts") or {})\n'
    fix = (
        '    accounts = data.get("accounts") or {}\n'
        "    if not accounts:\n"
        "        try:\n"
        "            from src.stats.strategy_pnl import account_breakdown\n"
        "\n"
        '            accounts = account_breakdown(ROOT / "runs")\n'
        "        except Exception as exc:\n"
        '            print(f"account breakdown failed: {exc}")\n'
        "    account_html = account_block(accounts)\n"
    )
    if anchor not in src:
        raise SystemExit("account_html anchor not found")
    shutil.copy2(DASH, DASH.with_suffix(".py.bak"))
    DASH.write_text(src.replace(anchor, fix, 1), encoding="utf-8")
    try:
        py_compile.compile(str(DASH), doraise=True)
    except py_compile.PyCompileError as exc:
        shutil.copy2(DASH.with_suffix(".py.bak"), DASH)
        raise SystemExit(f"compile failed, reverted:\n{exc}")
    print("patched: dashboard falls back to computing accounts itself")
else:
    print("fallback already present")

proc = subprocess.run([sys.executable, str(DASH)], capture_output=True, text=True)
print(proc.stdout.strip()[-400:])
if proc.returncode:
    print(proc.stderr[-1200:])
    raise SystemExit(proc.returncode)

page = (runs / "dashboard.html").read_text(encoding="utf-8")
print(f"acc divs: {page.count(chr(99) + 'lass=\"acc\"')}")
print(f"acc cards: {page.count('acc-card')}")
print(f"placeholders: {page.count('no hands yet')}")
