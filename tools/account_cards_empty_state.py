"""Account cards must render even with no hands since the cut."""

from __future__ import annotations

import json
import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

data = json.loads(Path("runs/strategy_pnl_dashboard.json").read_text(encoding="utf-8"))
accts = data.get("accounts") or {}
print(f"accounts in json: {list(accts)}")
for name, acct in accts.items():
    print(f"  {name}: hands={acct.get('hands')} days={len(acct.get('days') or [])}")
print(f"main daily rows: {len(data.get('daily') or [])}")

page = Path("runs/dashboard.html").read_text(encoding="utf-8")
print(f"html acc divs: {page.count(chr(99) + 'lass=\"acc\"')} acc-cards: {page.count('acc-card')}")

DASH = Path("tools/dashboard.py")
src = DASH.read_text(encoding="utf-8")
ANCHOR = '        parts.append("</div>")\n        blocks.append("".join(parts))'
FIX = (
    "        if len(parts) == 2:\n"
    '            parts.append(\'<p class="empty">no hands yet</p>\')\n'
    + ANCHOR
)

if "no hands yet" in src:
    print("placeholder already present")
elif ANCHOR in src:
    shutil.copy2(DASH, DASH.with_suffix(".py.bak"))
    DASH.write_text(src.replace(ANCHOR, FIX, 1), encoding="utf-8")
    try:
        py_compile.compile(str(DASH), doraise=True)
    except py_compile.PyCompileError as exc:
        shutil.copy2(DASH.with_suffix(".py.bak"), DASH)
        raise SystemExit(f"compile failed, reverted:\n{exc}")
    print("patched: empty accounts now render a placeholder")
else:
    raise SystemExit("anchor not found in account_block")

print("rebuilding data ...")
proc = subprocess.run(
    [sys.executable, "tools/strategy_profitability.py", "--update-canvas"],
    capture_output=True, text=True,
)
if proc.returncode:
    print(proc.stderr[-1200:])
    raise SystemExit(proc.returncode)

proc = subprocess.run([sys.executable, str(DASH)], capture_output=True, text=True)
if proc.returncode:
    print(proc.stderr[-1200:])
    raise SystemExit(proc.returncode)

page = Path("runs/dashboard.html").read_text(encoding="utf-8")
print(f"acc divs now: {page.count(chr(99) + 'lass=\"acc\"')}")
print(f"placeholders: {page.count('no hands yet')}")
print(f"two-column rule kept: {'repeat(2,minmax(0,1fr))' in page}")
