"""Trust preflop_raiser_anchor on a tie; keep the old reading when it is unset."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

SRC = Path("src/decision/team_preflop.py")
src = SRC.read_text(encoding="utf-8")

start = src.find("def _partner_matched_open(")
end = src.find("\n\n\ndef _top_other_anchor(", start)
if start == -1 or end == -1:
    raise SystemExit("boundaries not found")

NEW = '''def _partner_matched_open(snapshot: HandSnapshot, partner: SeatSnapshot) -> bool:
    """The partner has already called the open, so it is behind us, not ahead.

    Someone above the partner means the partner called. On a tie the tracker's
    preflop raiser decides: if it names the partner, the partner opened and the
    table called, so the partner stays the raiser.
    """
    other = _max_other_bet(snapshot, partner)
    if other <= 0.05:
        return False
    partner_bet = partner.street_bet or 0.0
    if partner_bet < other - 0.02:
        return True
    pfr = snapshot.preflop_raiser_anchor
    if pfr is not None:
        return pfr != partner.anchor
    return True
'''

backup = SRC.with_suffix(".py.bak")
shutil.copy2(SRC, backup)
SRC.write_text(src[:start] + NEW + src[end:], encoding="utf-8")

try:
    py_compile.compile(str(SRC), doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(backup, SRC)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

proc = subprocess.run(
    [sys.executable, "-m", "pytest", "tests/test_team_preflop.py",
     "tests/test_team_blinds.py", "-q"],
    capture_output=True, text=True,
)
print(proc.stdout.strip()[-2000:])
