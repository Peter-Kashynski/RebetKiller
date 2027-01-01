"""Hook the one-card nut flush ahead of the generic draw line."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

SRC = Path("src/decision/pairs_ak_strategy.py")
src = SRC.read_text(encoding="utf-8")

if "decide_one_card_nut_flush" in src:
    raise SystemExit("hook already present")

IMPORT_ANCHOR = "from src.decision.pair_strategy import _can_bet, _can_check, _can_raise, _facing_bet\n"
IMPORT_ADD = IMPORT_ANCHOR + "from src.decision.nut_flush import decide_one_card_nut_flush\n"

CALL_ANCHOR = """    if snapshot.street != "preflop":
        three_flush = _decide_set_or_straight_three_flush(snapshot)"""
CALL_ADD = """    if snapshot.street != "preflop":
        nut_flush = decide_one_card_nut_flush(snapshot)
        if nut_flush is not None:
            return nut_flush
        three_flush = _decide_set_or_straight_three_flush(snapshot)"""

if IMPORT_ANCHOR not in src or CALL_ANCHOR not in src:
    raise SystemExit("anchors not found")

backup = SRC.with_suffix(".py.bak")
shutil.copy2(SRC, backup)
src = src.replace(IMPORT_ANCHOR, IMPORT_ADD, 1)
src = src.replace(CALL_ANCHOR, CALL_ADD, 1)
SRC.write_text(src, encoding="utf-8")

try:
    py_compile.compile(str(SRC), doraise=True)
    py_compile.compile("src/decision/nut_flush.py", doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(backup, SRC)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

print("hooked")
