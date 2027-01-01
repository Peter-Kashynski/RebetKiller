"""Lightbox prev/next only cycles screenshots from the same day."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

DASH = Path("tools/dashboard.py")
src = DASH.read_text(encoding="utf-8")

OLD = '      tiles = Array.from(document.querySelectorAll(".tile")).filter((t) => t.dataset.full);'
NEW = (
    '      const scope = tile.closest("section.card") || document;\n'
    '      tiles = Array.from(scope.querySelectorAll(".tile")).filter((t) => t.dataset.full);'
)

if OLD not in src:
    raise SystemExit("lightbox line not found")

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
print(f"scoped selector present: {'tile.closest(\"section.card\")' in page}")
