"""Only hand the raise back to a stranger when the partner merely matched."""
from __future__ import annotations

import py_compile
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEAM = ROOT / "src" / "decision" / "team_preflop.py"
AA_TEST = ROOT / "tests" / "test_aa_reraise.py"

CHANGES: list[str] = []
MISSES: list[str] = []


def swap(text: str, old: str, new: str, label: str) -> str:
    if old not in text:
        MISSES.append(label)
        return text
    CHANGES.append(label)
    return text.replace(old, new, 1)


def main() -> None:
    t = TEAM.read_text(encoding="utf-8")
    t = swap(
        t,
        "    if raiser == partner.anchor and _partner_matched_open(snapshot, partner):\n"
        "        raiser = _top_other_anchor(snapshot, partner, bb) or raiser",
        "    if (\n"
        "        raiser == partner.anchor\n"
        "        and _partner_matched_open(snapshot, partner)\n"
        "        and (partner.street_bet or 0.0) <= _max_other_bet(snapshot, partner) + 0.02\n"
        "    ):\n"
        "        raiser = _top_other_anchor(snapshot, partner, bb) or raiser",
        "raise switch only when the partner merely matched",
    )

    tmp = TEAM.parent / "team.tmpcheck.py"
    tmp.write_text(t, encoding="utf-8")
    try:
        py_compile.compile(str(tmp), doraise=True)
    except py_compile.PyCompileError as exc:
        tmp.unlink()
        raise SystemExit(f"compile failed:\n{exc}")
    tmp.unlink()
    TEAM.write_text(t, encoding="utf-8")

    a = AA_TEST.read_text(encoding="utf-8")
    for old, new in (
        ('"team_premium_3bet_3bet_50"', '"team_premium_3bet_4bet_50"'),
        ('"team_premium_3bet_3bet_75"', '"team_premium_3bet_4bet_75"'),
    ):
        if old in a:
            a = a.replace(old, new)
            CHANGES.append(f"tests: {old} -> {new}")
    AA_TEST.write_text(a, encoding="utf-8")

    print("\n".join(f"  ok  {c}" for c in CHANGES) or "  (no changes)")
    for miss in MISSES:
        print(f"  ??  {miss}")

    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q", "--no-header",
         "-m", "not slow", "-p", "no:cacheprovider"],
        cwd=ROOT,
    )
    raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
