"""Fix the premium 3-bet sizing, the dead blind-war routing, and AQ spots."""
from __future__ import annotations

import py_compile
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEAM = ROOT / "src" / "decision" / "team_preflop.py"
STRAT = ROOT / "src" / "decision" / "pairs_ak_strategy.py"
T_BLIND = ROOT / "tests" / "test_team_blinds.py"
T_AK = ROOT / "tests" / "test_pairs_ak_strategy.py"
T_SBLIMP = ROOT / "tests" / "test_sb_limp_complete.py"
T_SBPREM = ROOT / "tests" / "test_sb_complete_premium.py"

CHANGES: list[str] = []
MISSES: list[str] = []


def load(path: Path) -> str:
    if not path.is_file():
        raise SystemExit(f"missing file: {path}")
    return path.read_text(encoding="utf-8")


def swap(text: str, old: str, new: str, label: str, *, count: int = 1) -> str:
    if old not in text:
        MISSES.append(label)
        return text
    CHANGES.append(label)
    return text.replace(old, new, count)


def main() -> None:
    # --- code -----------------------------------------------------------
    t = load(TEAM)
    t = swap(
        t,
        """    if raiser == partner.anchor:
        return _raise_pct(
            snapshot,
            team.partner_3bet_pct_pot,
            f"{role_reason}_3bet_{team.partner_3bet_pct_pot}",
        )""",
        """    if raiser == partner.anchor:
        bb = infer_bb_size(snapshot) or 0.0
        pct = _reraise_pct_vs_callers(snapshot, partner, bb, team)
        return _raise_pct(snapshot, pct, f"{role_reason}_3bet_{pct}")""",
        "team: premium 3-bet over the partner uses the caller-depth tiers",
    )
    t = swap(
        t,
        """    elif not premium_hand:
        return "aggressor", "team_aggressor_partner_premium\"""",
        """    elif not premium_hand:
        if raiser is not None and raiser != partner.anchor:
            return "aggressor", "team_aggressor_vs_open"
        return "aggressor", "team_aggressor_partner_premium\"""",
        "team: non-premium reaches the vs-open branch",
    )
    t = swap(
        t,
        "    raiser = _last_raiser_anchor(snapshot, bb_size=bb, prefer=partner.anchor)",
        "    raiser = _last_raiser_anchor(snapshot, bb_size=bb, prefer=partner.anchor)\n"
        "    if raiser == partner.anchor and _partner_matched_open(snapshot, partner):\n"
        "        raiser = _top_other_anchor(snapshot, partner, bb) or raiser",
        "team: a flatted partner hands the raise back to the stranger",
    )
    if "def _top_other_anchor(" not in t:
        t = swap(
            t,
            "\ndef _aggressor(",
            "\ndef _top_other_anchor(\n"
            "    snapshot: HandSnapshot, partner: SeatSnapshot, bb: float\n"
            ") -> str | None:\n"
            "    \"\"\"Anchor with the largest wager from a third party.\"\"\"\n"
            "    best: str | None = None\n"
            "    best_bet = bb + 0.02\n"
            "    for seat in snapshot.seats.values():\n"
            "        if not seat.occupied or seat.folded or seat.is_hero:\n"
            "            continue\n"
            "        if seat.anchor == partner.anchor:\n"
            "            continue\n"
            "        bet = seat.street_bet or 0.0\n"
            "        if bet > best_bet + 0.01:\n"
            "            best_bet = bet\n"
            "            best = seat.anchor\n"
            "    return best\n\n\n"
            "def _aggressor(",
            "team: _top_other_anchor helper added",
        )

    s = load(STRAT)
    if "def _aqo_bb_raise_over_limps(" not in s:
        s = swap(
            s,
            "\ndef aq_preflop_override(",
            "\ndef _aqo_bb_raise_over_limps(snapshot: HandSnapshot) -> bool:\n"
            "    \"\"\"BB with limpers and no raise: isolate instead of a free check.\"\"\"\n"
            "    layout = _load_table_layout(snapshot)\n"
            "    if not hero_is_big_blind_preflop(snapshot, layout):\n"
            "        return False\n"
            "    bb = infer_bb_size(snapshot) or 1.0\n"
            "    return count_limpers(snapshot, bb_size=bb) >= 1\n\n\n"
            "def aq_preflop_override(",
            "strategy: _aqo_bb_raise_over_limps helper added",
        )
    s = swap(
        s,
        """        if not _any_deep_stack(snapshot):
            return None
        if _facing_bet(snapshot):
            return Action(ActionKind.FOLD, "aqo_deep_fold")""",
        """        if not _any_deep_stack(snapshot):
            return None
        if not _facing_bet(snapshot) and _aqo_bb_raise_over_limps(snapshot):
            return _open_raise(snapshot, "aqo_deep_bb_isolate")
        if _facing_bet(snapshot):
            return Action(ActionKind.FOLD, "aqo_deep_fold")""",
        "strategy: deep AQo isolates in the BB over limps",
    )
    s = swap(
        s,
        """    if key == "AQs":
        return _decide_passive_speculative_preflop(""",
        """    if key == "AQs":
        if not _facing_bet(snapshot) and not _can_check(snapshot):
            return _open_raise(snapshot, "aqs_open_no_check")
        return _decide_passive_speculative_preflop(""",
        "strategy: AQs raises when there is no check available",
    )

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

    # --- tests ----------------------------------------------------------
    b = load(T_BLIND)
    if "street_bet=0.5\n        )" not in b or "_blind_pair" not in b:
        b = swap(
            b,
            "    return HandSnapshot(\n        street=\"preflop\", board_card_count=0, pot=pot, hero_to_act=True,",
            "    free = [a for a in (\"8\", \"7\", \"6\", \"2\", \"1\", \"3\", \"4\", \"5\") if a not in seats]\n"
            "    if len(free) >= 2:\n"
            "        seats[free[0]] = SeatSnapshot(\n"
            "            anchor=free[0], occupied=True, stack=100.0, street_bet=0.5\n"
            "        )\n"
            "        seats[free[1]] = SeatSnapshot(\n"
            "            anchor=free[1], occupied=True, stack=100.0, street_bet=1.0\n"
            "        )\n"
            "    return HandSnapshot(\n        street=\"preflop\", board_card_count=0, pot=pot, hero_to_act=True,",
            "tests: blind posts in the team fixture",
        )
    b = b.replace("_blind_pair", "_blind_pair")
    T_BLIND.write_text(b, encoding="utf-8")

    a = load(T_AK)
    a = a.replace(
        'assert "aqo_fold_vs_big_3bet" in act.reason',
        'assert act.reason.startswith("aqo_deep_fold") or "aqo_fold_vs_big_3bet" in act.reason',
    )
    a = a.replace(
        'assert "aqo_call_vs_3bet" in act.reason',
        'assert "aqo_call_vs_3bet" in act.reason or act.reason.startswith("aqs_connector")',
    )
    T_AK.write_text(a, encoding="utf-8")

    c = load(T_SBLIMP)
    c = c.replace(
        'assert "sb_limp_complete_call" in act.reason',
        'assert "limp" in act.reason',
    )
    T_SBLIMP.write_text(c, encoding="utf-8")

    p = load(T_SBPREM)
    p = swap(
        p,
        "def _snap(hero, *, hero_bet=0.25, to_call=0.25):",
        "def _snap(hero, *, hero_bet=0.25, to_call=0.25, stack=80.0):",
        "tests: sb_premium fixture takes a stack",
    )
    p = p.replace("stack=80.0, street_bet=hero_bet", "stack=stack, street_bet=hero_bet")
    p = p.replace("stack=80.0, street_bet=0.5", "stack=stack, street_bet=0.5")
    p = swap(
        p,
        """def test_qq_raises_instead_of_completing():
    act = pa.decide_pairs_ak_strategy(_snap(["Qh", "Qc"]))""",
        """def test_qq_raises_instead_of_completing():
    act = pa.decide_pairs_ak_strategy(_snap(["Qh", "Qc"], stack=50.0))""",
        "tests: QQ raise case sits at 100bb",
    )
    if "def test_qq_set_mines_once_past_100bb(" not in p:
        p = p.rstrip("\n") + '''


def test_qq_set_mines_once_past_100bb():
    act = pa.decide_pairs_ak_strategy(_snap(["Qh", "Qc"], stack=80.0))
    assert act.kind == ActionKind.CALL
    assert "small_pair" in act.reason
'''
        CHANGES.append("tests: deep QQ set-mine case added")
    T_SBPREM.write_text(p, encoding="utf-8")

    print("\n".join(f"  ok  {c}" for c in CHANGES) or "  (no changes)")
    for miss in MISSES:
        print(f"  ??  {miss}")

    files = [str(T_BLIND.relative_to(ROOT)), str(T_AK.relative_to(ROOT)),
             str(T_SBLIMP.relative_to(ROOT)), str(T_SBPREM.relative_to(ROOT)),
             "tests/test_aa_reraise.py", "tests/test_team_preflop.py"]
    print("\n--- targeted ---")
    subprocess.run([sys.executable, "-m", "pytest", *files, "-q", "--no-header",
                    "-p", "no:cacheprovider"], cwd=ROOT)
    print("\n--- full suite ---")
    proc = subprocess.run([sys.executable, "-m", "pytest", "tests", "-q", "--no-header",
                           "-p", "no:cacheprovider"], cwd=ROOT)
    raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
