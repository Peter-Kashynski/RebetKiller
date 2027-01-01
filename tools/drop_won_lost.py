"""Drop the won/lost count from the day stats row."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

DASH = Path("tools/dashboard.py")
src = DASH.read_text(encoding="utf-8")

lines = src.splitlines(keepends=True)
kept = [ln for ln in lines if "won / " not in ln or "lost</span>" not in ln]
removed = len(lines) - len(kept)
print(f"lines removed: {removed}")
for ln in lines:
    if ln not in kept:
        print(f"  {ln.strip()}")

if removed == 0:
    raise SystemExit("won/lost line not found")

backup = DASH.with_suffix(".py.bak")
shutil.copy2(DASH, backup)
DASH.write_text("".join(kept), encoding="utf-8")

try:
    py_compile.compile(str(DASH), doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(backup, DASH)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

proc = subprocess.run([sys.executable, str(DASH)], capture_output=True, text=True)
if proc.returncode:
    print(proc.stderr[-1200:])
    raise SystemExit(proc.returncode)

page = Path("runs/dashboard.html").read_text(encoding="utf-8")
print(f"won/lost in page: {'won / ' in page}")
print(f"hands stat kept: {'hands</span>' in page}")
print(f"bb/100 kept: {'bb/100' in page}")
