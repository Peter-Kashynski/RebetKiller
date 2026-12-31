"""Blind war is a position, not a bet size."""
from __future__ import annotations

import py_compile
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEAM = ROOT / "src" / "decision" / "team_preflop.py"
TEST = ROOT / "tests" / "test_team_blinds.py"

CHANGES: list[str] = []
MISSES: list[str] = []


def main() -> None:
    t = TEAM.read_text(encoding="utf-8")

    old_imports = "from src.decision.chart_preflop import is_preflop_spot\nfrom src.poker.position_8max import infer_bb_size"
    new_imports = (
        "from src.decision.chart_preflop import _load_table_layout, is_preflop_spot\n"
        "from src.poker.position_8max import hero_position_8max_with_fallback, infer_bb_size"
    )
    if "hero_position_8max_with_fallback" in t:
        CHANGES.append("team: imports already present")
    elif old_imports in t:
        t = t.replace(old_imports, new_imports, 1)
        CHANGES.append("team: position imports added")
    else:
        MISSES.append("team: position imports added")

    old_helper = '''def _blind_war_spot(snapshot: HandSnapshot, bb: float) -> bool:
    """Hero on the SB post facing the partner's raise: a steal spot."""
    if bb <= 0:
        return False
    hero = _hero_seat(snapshot)
    if hero is None:
        return False
    return abs((hero.street_bet or 0.0) - bb / 2.0) <= 0.05'''
    new_helper = '''def _blind_war_spot(snapshot: HandSnapshot, bb: float) -> bool:
    """Hero in the blinds: the 3-bet over the partner is a steal, not value."""
    if bb <= 0:
        return False
    layout = _load_table_layout(snapshot)
    return hero_position_8max_with_fallback(snapshot, layout) in ("SB", "BB")'''
    if "the 3-bet over the partner is a steal, not value" in t:
        CHANGES.append("team: blind war already positional")
    elif old_helper in t:
        t = t.replace(old_helper, new_helper, 1)
        CHANGES.append("team: blind war resolved by position")
    else:
        MISSES.append("team: blind war resolved by position")

    tmp = TEAM.parent / "team.tmpcheck.py"
    tmp.write_text(t, encoding="utf-8")
    try:
        py_compile.compile(str(tmp), doraise=True)
    except py_compile.PyCompileError as exc:
        tmp.unlink()
        raise SystemExit(f"compile failed:\n{exc}")
    tmp.unlink()
    TEAM.write_text(t, encoding="utf-8")

    x = TEST.read_text(encoding="utf-8")
    old = '''def test_premium_sb_three_bets_the_bb_raise_at_half_pot():
    # Our SB premium limped, BB raised to 4bb: 3-bet 50% pot.'''
    new = '''def test_premium_sb_three_bets_the_bb_raise_at_half_pot(monkeypatch):
    from src.poker.position_8max import TableLayout8

    # Pin the button so the hero resolves to the SB, not the BB.
    monkeypatch.setattr(
        "src.decision.team_preflop._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=(int(HERO) - 2) % 8 + 1),
    )
    # Our SB premium limped, BB raised to 4bb: 3-bet 50% pot.'''
    if "Pin the button so the hero resolves" in x:
        CHANGES.append("tests: SB case already pinned")
    elif old in x:
        x = x.replace(old, new, 1)
        CHANGES.append("tests: SB case pins the button")
    else:
        MISSES.append("tests: SB case pins the button")
    TEST.write_text(x, encoding="utf-8")

    print("\n".join(f"  ok  {c}" for c in CHANGES) or "  (no changes)")
    for miss in MISSES:
        print(f"  ??  {miss}")

    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q", "--no-header",
         "-m", "", "-p", "no:cacheprovider"],
        cwd=ROOT,
    )
    raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
