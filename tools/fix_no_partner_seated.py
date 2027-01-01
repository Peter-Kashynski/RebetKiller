"""No partner seat at the table: play solo, ignore any stale peer file."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

SRC = Path("src/decision/team_preflop.py")
src = SRC.read_text(encoding="utf-8")

OLD = """    partner = _partner_seat(snapshot, team)
    if partner is None and peer is None:
        return _fallback(snapshot, fallback, "team_no_partner")
    if partner is None:
        partner = SeatSnapshot(anchor="0", occupied=True)
"""

NEW = """    partner = _partner_seat(snapshot, team)
    if partner is None:
        # Nobody by the partner's name is seated: a peer file left over from an
        # earlier hand must not invent a partner.
        return _fallback(snapshot, fallback, "team_no_partner")
"""

if OLD not in src:
    raise SystemExit("partner block not found")

backup = SRC.with_suffix(".py.bak")
shutil.copy2(SRC, backup)
SRC.write_text(src.replace(OLD, NEW, 1), encoding="utf-8")

try:
    py_compile.compile(str(SRC), doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(backup, SRC)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

print("patched: no partner seat means solo play")

proc = subprocess.run(
    [sys.executable, "-m", "pytest", "tests/test_team_preflop.py",
     "tests/test_team_blinds.py", "-q"],
    capture_output=True, text=True,
)
print(proc.stdout.strip()[-2000:])
