"""Remove the all-time line; keep account cards for the current day only."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

DASH = Path("tools/dashboard.py")
backup = DASH.with_suffix(".py.bak")
shutil.copy2(DASH, backup)

lines = DASH.read_text(encoding="utf-8").splitlines(keepends=True)
removed = 0
out: list[str] = []
i = 0
while i < len(lines):
    if 'class="stats">all-time' in lines[i]:
        while i < len(lines) and "</p>" not in lines[i]:
            i += 1
        i += 1
        removed += 1
        continue
    out.append(lines[i])
    i += 1

src = "".join(out)
print(f"all-time line removed: {removed}")

if 'for day in acct.get("days") or []:' in src:
    src = src.replace(
        'for day in acct.get("days") or []:',
        'for day in (acct.get("days") or [])[-1:]:',
        1,
    )
    print("account cards limited to the newest day")
else:
    print("account day loop not found")

DASH.write_text(src, encoding="utf-8")

try:
    py_compile.compile(str(DASH), doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(backup, DASH)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

print("rebuilding data (applies the today cut) ...")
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
print(f"all-time gone: {'all-time' not in page}")
print(f"account cards: {page.count('acc-card')}")
print(f"card days: {sorted(set(page.split('data-acc-day=\"')[i].split('\"')[0] for i in range(1, page.count('data-acc-day=\"') + 1)))}")
