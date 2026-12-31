"""Raise the big-win screenshot threshold from 20bb to 40bb."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PNL = ROOT / "src" / "stats" / "strategy_pnl.py"
T_DAILY = ROOT / "tests" / "test_daily_top_wins.py"

CHANGES: list[str] = []
MISSES: list[str] = []


def swap(text: str, old: str, new: str, label: str) -> str:
    if old not in text:
        MISSES.append(label)
        return text
    CHANGES.append(label)
    return text.replace(old, new, 1)


def main() -> None:
    t = PNL.read_text(encoding="utf-8")
    t, n = re.subn(
        r"^DAILY_BIG_HAND_MIN_BB = [0-9.]+$",
        "DAILY_BIG_HAND_MIN_BB = 40.0",
        t,
        count=1,
        flags=re.M,
    )
    if n:
        CHANGES.append("threshold raised to 40bb")
    else:
        MISSES.append("threshold raised to 40bb")
    PNL.write_text(t, encoding="utf-8")

    d = T_DAILY.read_text(encoding="utf-8")
    d = swap(d, "test_daily_big_hands_over_20bb_wins_only", "test_daily_big_hands_over_40bb_wins_only", "test renamed")
    d = swap(d, "assert DAILY_BIG_HAND_MIN_BB == 20.0", "assert DAILY_BIG_HAND_MIN_BB == 40.0", "test expects 40bb")
    # 24.44bb no longer clears the bar; lift the fixture above it.
    d = swap(d, '"profit_chips": 12.22,', '"profit_chips": 22.22,', "team fixture chips")
    d = swap(d, '"profit_bb": 24.44,', '"profit_bb": 44.44,', "team fixture bb")
    d = swap(d, 'assert wins[0]["profit_bb"] == 24.44', 'assert wins[0]["profit_bb"] == 44.44', "team fixture assert")
    T_DAILY.write_text(d, encoding="utf-8")

    print("\n".join(f"  ok  {c}" for c in CHANGES) or "  (no changes)")
    for miss in MISSES:
        print(f"  ??  {miss}")

    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_daily_top_wins.py",
         "tests/test_strategy_pnl_daily.py", "tests/test_hand_showdown_capture.py",
         "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=ROOT,
    )
    raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
