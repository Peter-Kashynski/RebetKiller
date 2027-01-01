"""QQ deep gate: only live opponents count, never hero or the partner."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

SRC = Path("src/decision/pairs_ak_strategy.py")
src = SRC.read_text(encoding="utf-8")

if "deepest_opp" in src:
    raise SystemExit("already patched")

OLD = '''    deepest = 0.0
    for seat in snapshot.seats.values():
        if not seat.occupied or seat.folded or seat.stack is None:
            continue
        deepest = max(deepest, float(seat.stack))
    if deepest <= 0.05:
        return None
    return deepest / bb
'''

NEW = '''    partner = snapshot.partner_anchor
    deepest = 0.0
    for seat in snapshot.seats.values():
        if not seat.occupied or seat.folded or seat.stack is None:
            continue
        if seat.is_hero or (partner and seat.anchor == partner):
            continue
        deepest = max(deepest, float(seat.stack))
    if deepest <= 0.05:
        return None
    depth = deepest / bb
    import os

    if os.environ.get("REBET_DEBUG_QQ"):
        print(f"[qq_deep] bb={bb:.2f} deepest_opp={deepest:.2f} = {depth:.1f}bb")
    return depth
'''

if OLD not in src:
    raise SystemExit("_deepest_live_stack_bb body not found")

backup = SRC.with_suffix(".py.bak")
shutil.copy2(SRC, backup)
SRC.write_text(src.replace(OLD, NEW, 1), encoding="utf-8")

try:
    py_compile.compile(str(SRC), doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(backup, SRC)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

print("patched: hero and partner stacks excluded from the QQ deep gate")

proc = subprocess.run(
    [sys.executable, "-m", "pytest", "tests/test_qq_small_pair.py",
     "tests/test_team_preflop.py", "-q"],
    capture_output=True, text=True,
)
print(proc.stdout.strip()[-2000:])
