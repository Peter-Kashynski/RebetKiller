"""Print the regions behind the current failures, with line numbers."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

TARGETS = {
    "src/decision/team_preflop.py": [
        r"def _reraise_pct_vs_callers\(",
        r"def _premium\(",
        r"def _role_for_hand\(",
        r"def _aggressor\(",
        r"def .*premium_flat.*\(",
        r"def .*premium_4bet.*\(",
        r"def .*partner_matched_open.*\(",
        r"def .*blind.*\(",
    ],
    "src/decision/pairs_ak_strategy.py": [
        r"def _any_deep_stack\(",
        r"def aq_preflop_override\(",
        r"def _decide_aqo_preflop\(",
        r"def _decide_sb_limped_cheap_complete\(",
        r"def _sb_limped_half_bb_complete_spot\(",
    ],
    "tests/test_aa_reraise.py": [r"def _cfg\(", r"def _snap\("],
    "tests/test_team_blinds.py": [r"def _snap\(", r"def _cfg\(", r"def _act\("],
    "tests/test_sb_complete_premium.py": [r"def _snap\("],
}


def block(lines: list[str], start: int) -> list[str]:
    out = [f"{start + 1:4d}: {lines[start].rstrip()}"]
    for i in range(start + 1, min(len(lines), start + 90)):
        if re.match(r"^(def |class |@)", lines[i]):
            break
        out.append(f"{i + 1:4d}: {lines[i].rstrip()}")
    return out


for rel, patterns in TARGETS.items():
    path = ROOT / rel
    print(f"\n===== {rel} =====")
    if not path.is_file():
        print("  missing")
        continue
    lines = path.read_text(encoding="utf-8").splitlines()
    seen: set[int] = set()
    for pat in patterns:
        rx = re.compile(pat)
        hits = [i for i, line in enumerate(lines) if rx.match(line)]
        if not hits:
            print(f"  -- {pat} : NOT FOUND")
        for i in hits:
            if i in seen:
                continue
            seen.add(i)
            print("\n".join(block(lines, i)))
            print()
