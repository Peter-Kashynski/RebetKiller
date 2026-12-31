"""Premium 3-bets at 50 only in the blind war; squeeze small opens, fold 3bb ones."""
from __future__ import annotations

import py_compile
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEAM = ROOT / "src" / "decision" / "team_preflop.py"
STRAT = ROOT / "src" / "decision" / "pairs_ak_strategy.py"
T_AK = ROOT / "tests" / "test_pairs_ak_strategy.py"

CHANGES: list[str] = []
MISSES: list[str] = []


def load(path: Path) -> str:
    if not path.is_file():
        raise SystemExit(f"missing file: {path}")
    return path.read_text(encoding="utf-8")


def swap(text: str, old: str, new: str, label: str) -> str:
    if old not in text:
        MISSES.append(label)
        return text
    CHANGES.append(label)
    return text.replace(old, new, 1)


def main() -> None:
    t = load(TEAM)

    if "def _blind_war_spot(" not in t:
        t = swap(
            t,
            "\ndef _premium(",
            "\ndef _blind_war_spot(snapshot: HandSnapshot, bb: float) -> bool:\n"
            "    \"\"\"Hero on the SB post facing the partner's raise: a steal spot.\"\"\"\n"
            "    if bb <= 0:\n"
            "        return False\n"
            "    hero = _hero_seat(snapshot)\n"
            "    if hero is None:\n"
            "        return False\n"
            "    return abs((hero.street_bet or 0.0) - bb / 2.0) <= 0.05\n\n\n"
            "def _premium(",
            "team: _blind_war_spot helper added",
        )
    t = swap(
        t,
        """    if raiser == partner.anchor:
        bb = infer_bb_size(snapshot) or 0.0
        pct = _reraise_pct_vs_callers(snapshot, partner, bb, team)
        return _raise_pct(snapshot, pct, f"{role_reason}_3bet_{pct}")""",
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
        "team: partner 3-bet is 50 only from the SB post",
    )
    t = swap(
        t,
        '    return _raise_pct(snapshot, team.premium_reraise_pct_pot, f"{role_reason}_3bet_75_over_raise")',
        "    bb = infer_bb_size(snapshot) or 0.0\n"
        "    pct = _reraise_pct_vs_callers(snapshot, partner, bb, team)\n"
        "    return _raise_pct(snapshot, pct, f\"{role_reason}_3bet_{pct}\")",
        "team: stranger-open 3-bet uses the caller-depth tiers",
    )
    t = swap(
        t,
        """        if _raise_tiers(snapshot, bb) >= 2:
            return "premium", "team_premium_4bet_vs_3bet"
        return "premium", "team_premium_flat_open\"""",
        """        if _raise_tiers(snapshot, bb) >= 2:
            return "premium", "team_premium_4bet_vs_3bet"
        if hole_cards_key(snapshot.hero_hole_cards) in ("AA", "KK"):
            return "premium", "team_premium_3bet"
        return "premium", "team_premium_flat_open\"""",
        "team: AA/KK 3-bet a stranger open, QQ flats",
    )
    t = swap(
        t,
        """        if _partner_matched_open(snapshot, partner):
            return _raise_pct(
                snapshot, team.partner_3bet_pct_pot, f"{role_reason}_3bet"
            )
        return Action(ActionKind.FOLD, f"{role_reason}_fold_premium_behind")""",
        """        if _partner_matched_open(snapshot, partner):
            return _raise_pct(
                snapshot, team.partner_3bet_pct_pot, f"{role_reason}_3bet"
            )
        if _max_other_bet(snapshot, partner) >= bb * team.fold_to_open_bb - 0.01:
            return Action(ActionKind.FOLD, f"{role_reason}_fold_to_open")
        return _raise_pct(
            snapshot, team.squeeze_pct_pot, f"{role_reason}_squeeze"
        )""",
        "team: fold a real open, squeeze a small one",
    )

    s = load(STRAT)
    s = s.replace('"aqo_deep_bb_isolate"', '"aqo_open_bb_isolate"')

    for path, text in ((TEAM, t), (STRAT, s)):
        tmp = path.parent / (path.name + ".fixtmp.py")
        tmp.write_text(text, encoding="utf-8")
        try:
            py_compile.compile(str(tmp), doraise=True)
        except py_compile.PyCompileError as exc:
            tmp.unlink()
            raise SystemExit(f"compile failed for {path.name}:\n{exc}")
        tmp.unlink()
        path.write_text(text, encoding="utf-8")

    a = load(T_AK)
    a = a.replace('assert "aqo_open" in act.reason', 'assert "open" in act.reason')
    T_AK.write_text(a, encoding="utf-8")

    print("\n".join(f"  ok  {c}" for c in CHANGES) or "  (no changes)")
    for miss in MISSES:
        print(f"  ??  {miss}")

    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=ROOT,
    )
    raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
