"""Two account cards per row on a normal viewport."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

DASH = Path("tools/dashboard.py")
src = DASH.read_text(encoding="utf-8")

OLD = (
    ".accs{{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));"
    "gap:16px;margin-bottom:20px}}"
)
NEW = (
    ".accs{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));"
    "gap:16px;margin-bottom:20px}}\n"
    "@media (max-width:900px){{.accs{{grid-template-columns:1fr}}}}"
)

if OLD not in src:
    raise SystemExit("accs rule not found")

backup = DASH.with_suffix(".py.bak")
shutil.copy2(DASH, backup)
DASH.write_text(src.replace(OLD, NEW, 1), encoding="utf-8")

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
print(f"two-column rule present: {'repeat(2,minmax(0,1fr))' in page}")
print(f"narrow fallback present: {'max-width:900px' in page}")
print(f"account cards: {page.count('acc-card')}")
