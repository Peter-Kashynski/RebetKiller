"""Partner opened and got called: the partner is the raiser, not a caller."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

SRC = Path("src/decision/team_preflop.py")
src = SRC.read_text(encoding="utf-8")

OLD = '''def _partner_matched_open(snapshot: HandSnapshot, partner: SeatSnapshot) -> bool:
    """The partner has already called the open, so it is behind us, not ahead."""
    other = _max_other_bet(snapshot, partner)
    if other <= 0.05:
        return False
    return (partner.street_bet or 0.0) >= other - 0.02
'''

NEW = '''def _partner_matched_open(snapshot: HandSnapshot, partner: SeatSnapshot) -> bool:
    """The partner has already called the open, so it is behind us, not ahead.

    Only true when someone is actually above the partner, or the tracker names a
    third party as the preflop raiser. When the partner is the top bettor and
    the table merely called, the partner opened and stays the raiser.
    """
    other = _max_other_bet(snapshot, partner)
    if other <= 0.05:
        return False
    partner_bet = partner.street_bet or 0.0
    if partner_bet < other - 0.02:
        return True
    pfr = snapshot.preflop_raiser_anchor
    if pfr and pfr != partner.anchor:
        seat = snapshot.seats.get(pfr)
        if seat is not None and (seat.street_bet or 0.0) >= partner_bet - 0.02:
            return True
    return False
'''

if OLD not in src:
    raise SystemExit("_partner_matched_open body not found")

backup = SRC.with_suffix(".py.bak")
shutil.copy2(SRC, backup)
SRC.write_text(src.replace(OLD, NEW, 1), encoding="utf-8")

try:
    py_compile.compile(str(SRC), doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(backup, SRC)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

print("patched: partner open no longer read as a call")

proc = subprocess.run(
    [sys.executable, "-m", "pytest", "tests/test_team_preflop.py",
     "tests/test_team_blinds.py", "-q"],
    capture_output=True, text=True,
)
print(proc.stdout.strip()[-2500:])
if proc.returncode:
    print(proc.stderr[-600:])
