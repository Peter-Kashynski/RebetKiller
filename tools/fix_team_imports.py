"""Ensure team_preflop imports _load_table_layout and the position fallback."""
from __future__ import annotations

import py_compile
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEAM = ROOT / "src" / "decision" / "team_preflop.py"

CHANGES: list[str] = []
MISSES: list[str] = []


def ensure_import(text: str, module: str, name: str) -> str:
    label = f"import {name} from {module}"
    if re.search(rf"^from {re.escape(module)} import \([^)]*\b{name}\b", text, re.S | re.M):
        CHANGES.append(f"already: {label}")
        return text
    if re.search(rf"^from {re.escape(module)} import (?!\()[^\n]*\b{name}\b", text, re.M):
        CHANGES.append(f"already: {label}")
        return text

    m = re.search(rf"^from {re.escape(module)} import \(\n", text, re.M)
    if m:
        text = text[: m.end()] + f"    {name},\n" + text[m.end():]
        CHANGES.append(label)
        return text

    m = re.search(rf"^from {re.escape(module)} import [^\n(]+\n", text, re.M)
    if m:
        line = m.group(0).rstrip("\n")
        text = text.replace(m.group(0), f"{line}, {name}\n", 1)
        CHANGES.append(label)
        return text

    m = re.search(r"^from src\.[^\n]*\n", text, re.M)
    if m:
        text = text[: m.end()] + f"from {module} import {name}\n" + text[m.end():]
        CHANGES.append(f"added line: {label}")
        return text

    MISSES.append(label)
    return text


def main() -> None:
    text = TEAM.read_text(encoding="utf-8")
    text = ensure_import(text, "src.decision.chart_preflop", "_load_table_layout")
    text = ensure_import(text, "src.poker.position_8max", "hero_position_8max_with_fallback")

    tmp = TEAM.parent / "team.tmpcheck.py"
    tmp.write_text(text, encoding="utf-8")
    try:
        py_compile.compile(str(tmp), doraise=True)
    except py_compile.PyCompileError as exc:
        tmp.unlink()
        raise SystemExit(f"compile failed:\n{exc}")
    tmp.unlink()
    TEAM.write_text(text, encoding="utf-8")

    print("\n".join(f"  ok  {c}" for c in CHANGES) or "  (no changes)")
    for miss in MISSES:
        print(f"  ??  {miss}")

    proc = subprocess.run(
        [sys.executable, "-m", "pytest",
         "tests/test_team_blinds.py::test_premium_sb_three_bets_the_bb_raise_at_half_pot",
         "tests/test_team_preflop.py::test_premium_utg_three_bets_partner_bb_raise",
         "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=ROOT,
    )
    raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
