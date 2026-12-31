"""Premium flats a stranger open; the non-premium 3-bets and the premium 4-bets."""
from __future__ import annotations

import py_compile
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEAM = ROOT / "src" / "decision" / "team_preflop.py"
AA_TEST = ROOT / "tests" / "test_aa_reraise.py"
TEAM_TEST = ROOT / "tests" / "test_team_preflop.py"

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

    # 1. premium always flats a single stranger open
    t = swap(
        t,
        """        if _raise_tiers(snapshot, bb) >= 2:
            return "premium", "team_premium_4bet_vs_3bet"
        if hole_cards_key(snapshot.hero_hole_cards) in ("AA", "KK"):
            return "premium", "team_premium_3bet"
        return "premium", "team_premium_flat_open\"""",
        """        if _raise_tiers(snapshot, bb) >= 2:
            return "premium", "team_premium_4bet_vs_3bet"
        return "premium", "team_premium_flat_open\"""",
        "role: premium flats instead of 3-betting",
    )

    # 2. over the partner's 3-bet the premium 4-bets; the 50% stays for the blind war
    t = swap(
        t,
        """    if raiser == partner.anchor:
        bb = infer_bb_size(snapshot) or 0.0
        if _blind_war_spot(snapshot, bb):
            return _raise_pct(
                snapshot,
                team.partner_3bet_pct_pot,
                f"{role_reason}_3bet_{team.partner_3bet_pct_pot}",
            )
        pct = _reraise_pct_vs_callers(snapshot, partner, bb, team)
        return _raise_pct(snapshot, pct, f"{role_reason}_3bet_{pct}")""",
        """    if raiser == partner.anchor:
        bb = infer_bb_size(snapshot) or 0.0
        pct = _reraise_pct_vs_callers(snapshot, partner, bb, team)
        if _raise_tiers(snapshot, bb) >= 2:
            # Partner 3-bet the stranger's open: 4-bet, do not call.
            return _raise_pct(snapshot, pct, f"{role_reason}_4bet_{pct}")
        if _blind_war_spot(snapshot, bb):
            return _raise_pct(
                snapshot,
                team.partner_3bet_pct_pot,
                f"{role_reason}_3bet_{team.partner_3bet_pct_pot}",
            )
        return _raise_pct(snapshot, pct, f"{role_reason}_3bet_{pct}")""",
        "sizing: 4-bet over the partner's 3-bet",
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

    # 3. the AA fixtures now describe a 3-bet from the partner, not an open
    a = AA_TEST.read_text(encoding="utf-8")
    a = swap(a, 'street_bet=8.0, name="johnbowerisanit"', 'street_bet=24.0, name="johnbowerisanit"', "aa fixture: partner 3-bets")
    a = swap(a, "to_call=8.0", "to_call=24.0", "aa fixture: to_call follows the 3-bet")
    AA_TEST.write_text(a, encoding="utf-8")

    # 4. the premium flattng a stranger open is now the expected line
    if "def test_premium_flats_a_stranger_open" not in TEAM_TEST.read_text(encoding="utf-8"):
        with open(TEAM_TEST, "a", encoding="utf-8") as fh:
            fh.write('''

def test_premium_flats_a_stranger_open():
    act = decide_team_preflop(
        _snap(third_bet=6.0), team=_cfg(), fallback=_stub, peer=["7c", "2d"],
    )
    assert act.kind == ActionKind.CALL
    assert act.reason == "team_premium_flat_open_call"


def test_non_premium_three_bets_the_premium_flat():
    act = decide_team_preflop(
        _snap(hero_cards=("7c", "2d"), third_bet=6.0, partner_bet=6.0),
        team=_cfg(), fallback=_stub, peer=["Ah", "Ad"],
    )
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 50


def test_non_premium_folds_to_the_premium_four_bet():
    act = decide_team_preflop(
        _snap(hero_cards=("7c", "2d"), third_bet=6.0, partner_bet=24.0),
        team=_cfg(), fallback=_stub, peer=["Ah", "Ad"],
    )
    assert act.kind == ActionKind.FOLD
''')
        CHANGES.append("tests: premium-flat / 3-bet / fold chain")

    print("\n".join(f"  ok  {c}" for c in CHANGES) or "  (no changes)")
    for miss in MISSES:
        print(f"  ??  {miss}")

    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_team_preflop.py",
         "tests/test_team_blinds.py", "tests/test_aa_reraise.py",
         "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=ROOT,
    )
    raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
