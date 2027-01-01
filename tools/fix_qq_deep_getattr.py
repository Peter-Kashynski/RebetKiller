"""Read partner_anchor defensively so test stubs work."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

SRC = Path("src/decision/pairs_ak_strategy.py")
src = SRC.read_text(encoding="utf-8")

OLD = "    partner = snapshot.partner_anchor\n"
NEW = '    partner = getattr(snapshot, "partner_anchor", None)\n'

if OLD not in src:
    raise SystemExit("line not found")

backup = SRC.with_suffix(".py.bak")
shutil.copy2(SRC, backup)
SRC.write_text(src.replace(OLD, NEW, 1), encoding="utf-8")

try:
    py_compile.compile(str(SRC), doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(backup, SRC)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

proc = subprocess.run(
    [sys.executable, "-m", "pytest", "tests/test_qq_small_pair.py",
     "tests/test_team_preflop.py", "-q"],
    capture_output=True, text=True,
)
print(proc.stdout.strip()[-1500:])
