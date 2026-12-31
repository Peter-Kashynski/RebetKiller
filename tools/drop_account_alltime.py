"""Remove any all-time total from the account cards."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

DASH = Path("tools/dashboard.py")
src = DASH.read_text(encoding="utf-8")

hits = src.count("all-time")
print(f"'all-time' occurrences before: {hits}")
for i, line in enumerate(src.splitlines(), 1):
    if "all-time" in line:
        print(f"  {i}: {line.strip()[:110]}")

backup = DASH.with_suffix(".py.bak")
shutil.copy2(DASH, backup)

lines = [ln for ln in src.splitlines(keepends=True) if "all-time" not in ln]
patched = "".join(lines)
patched = patched.replace(
    '        total = acct.get("total_bb", 0.0)\n'
    '        cls = "pos" if total >= 0 else "neg"\n',
    "",
    1,
)
DASH.write_text(patched, encoding="utf-8")

try:
    py_compile.compile(str(DASH), doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(backup, DASH)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

print(f"'all-time' occurrences after: {patched.count('all-time')}")

proc = subprocess.run([sys.executable, str(DASH)], capture_output=True, text=True)
if proc.returncode:
    print(proc.stderr[-1200:])
    raise SystemExit(proc.returncode)

page = Path("runs/dashboard.html").read_text(encoding="utf-8")
print(f"all-time in page: {page.count('all-time')}")
print(f"account cards: {page.count('acc-card')}")
print(f"two-column rule: {'repeat(2,minmax(0,1fr))' in page}")
