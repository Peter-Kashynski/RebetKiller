"""Rename the browser dashboard title from 'RebetKiller P&L' to 'Dashboard'."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

OLD_VARIANTS = ["RebetKiller P&L", "RebetKiller P&amp;L"]
NEW = "Dashboard"

path = Path("tools/dashboard.py")
if not path.exists():
    raise SystemExit(f"missing {path} -- run from the repo root")

src = path.read_text(encoding="utf-8")

found = sum(src.count(v) for v in OLD_VARIANTS)
if found == 0:
    print(f"no old title left; '{NEW}' occurrences: {src.count(NEW)}")
    raise SystemExit(0)

backup = path.with_suffix(path.suffix + ".bak")
shutil.copy2(path, backup)
print(f"backup -> {backup}")

patched = src
replaced = 0
for v in OLD_VARIANTS:
    n = patched.count(v)
    if n:
        patched = patched.replace(v, NEW)
        replaced += n

path.write_text(patched, encoding="utf-8")

try:
    py_compile.compile(str(path), doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(backup, path)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

print(f"replaced {replaced} occurrence(s)")
for i, line in enumerate(patched.splitlines(), 1):
    if NEW in line:
        print(f"  {i}: {line.strip()[:130]}")

print("\nregenerating runs/dashboard.html ...")
proc = subprocess.run([sys.executable, str(path)], capture_output=True, text=True)
if proc.returncode != 0:
    print(proc.stdout[-2000:])
    print(proc.stderr[-2000:])
    raise SystemExit(f"dashboard.py exited {proc.returncode}")

out = Path("runs/dashboard.html")
if not out.exists():
    raise SystemExit("runs/dashboard.html was not written")

html = out.read_text(encoding="utf-8")
print(f"<title>Dashboard</title> present: {'<title>Dashboard</title>' in html}")
print(f"old title still present: {'RebetKiller P&L' in html}")
print(f"button present: {'Open in browser' in html.lower()}")
