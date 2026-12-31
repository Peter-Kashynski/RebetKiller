"""Deep stacks: AQs postflop stays on the suited-ace lines, no AK top-pair blasting."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

SRC = Path("src/decision/pairs_ak_strategy.py")
src = SRC.read_text(encoding="utf-8")

if "_aq_deep_suited_ace" in src:
    raise SystemExit("already patched")

OLD = '''def _decide_aqo_postflop(snapshot: HandSnapshot) -> Action:
    dp = _decide_board_trips_and_dp_boat(snapshot)
    if dp is not None:
        return dp
    if _aqo_called_preflop_3bet(snapshot) and _aqo_just_queen_no_ace_or_king(snapshot):
        return _decide_aqo_3bet_queen_check_call(snapshot)
    if _aqo_flopped_strong_top_pair(snapshot):
        return _decide_ak_postflop(snapshot)
'''

NEW = '''def _aq_deep_suited_ace(snapshot: HandSnapshot) -> bool:
    """Deep stacks: AQs is only a suited ace, so the AK top-pair lines stand down."""
    if hole_cards_key(snapshot.hero_hole_cards) != "AQs":
        return False
    return _any_deep_stack(snapshot)


def _decide_aqo_postflop(snapshot: HandSnapshot) -> Action:
    dp = _decide_board_trips_and_dp_boat(snapshot)
    if dp is not None:
        return dp
    if _aqo_called_preflop_3bet(snapshot) and _aqo_just_queen_no_ace_or_king(snapshot):
        return _decide_aqo_3bet_queen_check_call(snapshot)
    if _aq_deep_suited_ace(snapshot):
        return _decide_suited_connector_postflop(snapshot)
    if _aqo_flopped_strong_top_pair(snapshot):
        return _decide_ak_postflop(snapshot)
'''

if OLD not in src:
    raise SystemExit("aqo postflop body not found")

backup = SRC.with_suffix(".py.bak")
shutil.copy2(SRC, backup)
SRC.write_text(src.replace(OLD, NEW, 1), encoding="utf-8")

try:
    py_compile.compile(str(SRC), doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(backup, SRC)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

print("patched: deep AQs routed to the suited-ace line")

proc = subprocess.run(
    [sys.executable, "-m", "pytest", "tests/test_pairs_ak_strategy.py", "-q"],
    capture_output=True, text=True,
)
print(proc.stdout.strip()[-2500:])
if proc.returncode:
    print(proc.stderr[-800:])
