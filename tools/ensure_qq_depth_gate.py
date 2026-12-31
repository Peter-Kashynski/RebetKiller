"""Gate QQ's small-pair lines behind a 100bb depth check.

Works from the untouched repo (QQ fully premium). Idempotent:
    python tools\ensure_qq_depth_gate.py
"""
from __future__ import annotations

import py_compile
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RANGES = ROOT / "src" / "strategy" / "pairs_ak_ranges.py"
STRATEGY = ROOT / "src" / "decision" / "pairs_ak_strategy.py"
TEAM = ROOT / "src" / "decision" / "team_preflop.py"
QQ_TEST = ROOT / "tests" / "test_qq_small_pair.py"

CHANGES: list[str] = []
MISSES: list[str] = []

QQ_TEST_SRC = '''"""QQ set-mines with 22-JJ past 100bb; at 100bb or less it stays premium."""
from __future__ import annotations

from src.decision.pairs_ak_strategy import qq_deep_stack, qq_plays_as_small_pair
from src.decision.team_preflop import PREMIUM_KEYS
from src.poker.range_build import pairs_at_least
from src.strategy.pairs_ak_ranges import PREMIUM_PAIRS, SMALL_PAIRS


class _Seat:
    def __init__(self, anchor: str, stack: float, *, hero: bool = False) -> None:
        self.anchor = anchor
        self.stack = stack
        self.is_hero = hero
        self.occupied = True
        self.folded = False
        self.street_bet = 0.0
        self.checked = False
        self.name = ""


class _Snap:
    """Postflop snapshot: no street bets, so the blind size reads as 1.0."""

    def __init__(self, cards: list[str], stacks: list[float]) -> None:
        self.hero_hole_cards = cards
        self.board_cards = ["2c", "7d", "Jh"]
        self.street = "flop"
        self.seats = {
            str(i): _Seat(str(i), s, hero=(i == 1)) for i, s in enumerate(stacks, 1)
        }


def test_qq_is_premium_at_100bb() -> None:
    snap = _Snap(["Qh", "Qd"], [100.0, 100.0])
    assert qq_deep_stack(snap) is False
    assert qq_plays_as_small_pair(snap) is False


def test_qq_set_mines_past_100bb() -> None:
    snap = _Snap(["Qh", "Qd"], [100.0, 160.0])
    assert qq_plays_as_small_pair(snap) is True


def test_kk_stays_premium_however_deep() -> None:
    snap = _Snap(["Kh", "Kd"], [100.0, 400.0])
    assert qq_plays_as_small_pair(snap) is False


def test_static_sets_keep_qq_premium() -> None:
    assert PREMIUM_PAIRS == pairs_at_least("Q")
    assert "QQ" in PREMIUM_PAIRS
    assert "QQ" not in SMALL_PAIRS
    assert "QQ" in PREMIUM_KEYS


def test_team_specials_are_present() -> None:
    import src.decision.team_preflop as team_preflop

    assert hasattr(team_preflop, "_postflop_qq_vs_ak")
    assert hasattr(team_preflop, "_qq_deep")


def test_dispatch_routes_deep_qq_to_the_small_pair_line() -> None:
    import inspect

    from src.decision import pairs_ak_strategy as strategy

    src = inspect.getsource(strategy._decide_pairs_ak_strategy)
    assert "qq_plays_as_small_pair" in src
    assert "_decide_small_pair_preflop" in src
    assert "_decide_small_pair_postflop" in src
'''

QQ_VS_AK = '''def _postflop_qq_vs_ak(snapshot: HandSnapshot, peer: list[str]) -> Action | None:
    """Flop rules when the team holds QQ and AK together. None = normal rules."""
    if snapshot.street != "flop" or not snapshot.hero_to_act:
        return None
    from src.poker.hand_strength import card_rank

    hero_key = hole_cards_key(snapshot.hero_hole_cards)
    peer_key = hole_cards_key(peer)
    if {hero_key, peer_key} not in ({"QQ", "AKs"}, {"QQ", "AKo"}):
        return None
    ranks = {card_rank(c) for c in snapshot.board_cards}
    ak_paired = bool(ranks & {14, 13})
    qq_set = 12 in ranks
    hero_is_ak = hero_key in ("AKs", "AKo")
    facing = _facing_bet(snapshot)
    if ak_paired and not qq_set:
        if hero_is_ak:
            if facing:
                return Action(ActionKind.CALL, "team_flop_ak_paired_call")
            return Action(ActionKind.BET_HALF_POT, "team_flop_ak_paired_bet")
        if facing:
            return Action(ActionKind.FOLD, "team_flop_ak_paired_qq_fold")
        return Action(ActionKind.CHECK, "team_flop_ak_paired_qq_check")
    if not ak_paired:
        if hero_is_ak:
            if facing:
                return Action(ActionKind.FOLD, "team_flop_qq_overpair_ak_fold")
            return Action(ActionKind.CHECK, "team_flop_qq_overpair_ak_check")
        if facing:
            return Action(ActionKind.CALL, "team_flop_qq_overpair_qq_call")
        return Action(ActionKind.BET_HALF_POT, "team_flop_qq_overpair_bet")
    return None


'''

QQ_DEPTH = '''QQ_DEEP_STACK_BB = 100.0


def _deepest_live_stack_bb(snapshot: HandSnapshot) -> float | None:
    """Deepest live stack in big blinds, or None when the blind size is unknown."""
    if snapshot.street == "preflop":
        bb = _preflop_bb_size(snapshot)
    else:
        bb = infer_bb_size(snapshot)
    if bb is None or bb <= 0.05:
        return None
    deepest = 0.0
    for seat in snapshot.seats.values():
        if not seat.occupied or seat.folded or seat.stack is None:
            continue
        deepest = max(deepest, float(seat.stack))
    if deepest <= 0.05:
        return None
    return deepest / bb


def qq_deep_stack(snapshot: HandSnapshot) -> bool:
    """Someone live is deeper than 100bb — QQ drops out of the premium tier."""
    depth = _deepest_live_stack_bb(snapshot)
    return depth is not None and depth > QQ_DEEP_STACK_BB + 0.05


def qq_plays_as_small_pair(snapshot: HandSnapshot) -> bool:
    """Hero holding QQ while the table is deeper than 100bb: set-mine with 22-JJ."""
    if hole_cards_key(snapshot.hero_hole_cards) != "QQ":
        return False
    return qq_deep_stack(snapshot)


'''


def load(path: Path) -> str:
    if not path.is_file():
        raise SystemExit(f"missing file: {path}")
    return path.read_text(encoding="utf-8")


def sub(text: str, pattern: str, repl: str, label: str, *, flags: int = 0) -> str:
    new, n = re.subn(pattern, repl, text, count=1, flags=flags)
    if n:
        CHANGES.append(label)
    else:
        MISSES.append(label)
    return new


def main() -> None:
    texts = {p: load(p) for p in (RANGES, STRATEGY, TEAM)}

    # --- 1. ranges: only touched if the earlier static patch ran --------
    t = texts[RANGES]
    if '| frozenset({"QQ"})' in t:
        t = sub(
            t,
            r'^SMALL_PAIRS: frozenset\[str\] = pairs_between\("2", "J"\) \| frozenset\(\{"QQ"\}\)(.*)$',
            r'SMALL_PAIRS: frozenset[str] = pairs_between("2", "J")\1',
            "ranges: QQ back out of SMALL_PAIRS",
            flags=re.M,
        )
    if 'pairs_at_least("K")' in t:
        t = sub(
            t,
            r'^PREMIUM_PAIRS: frozenset\[str\] = pairs_at_least\("K"\)(.*)$',
            r'PREMIUM_PAIRS: frozenset[str] = pairs_at_least("Q")\1',
            "ranges: PREMIUM_PAIRS back to QQ+",
            flags=re.M,
        )
    texts[RANGES] = t

    # --- 2. strategy: stackoff + docstrings, then the depth gate --------
    t = texts[STRATEGY]
    if 'pairs_at_least("K")' in t:
        t = t.replace('key in pairs_at_least("K")', 'key in pairs_at_least("Q")')
        CHANGES.append("strategy: stackoff back to QQ+")
    if "KK+" in t:
        t = t.replace("KK+", "QQ+")
        CHANGES.append("strategy: docstrings QQ+")
    if "22\u2013QQ" in t:
        t = t.replace("22\u2013QQ", "22\u2013JJ")
        CHANGES.append("strategy: docstrings 22-JJ")

    if "def qq_deep_stack(" not in t:
        t = sub(
            t,
            r"\ndef _spec_four_straight_board_without_top\(",
            "\n" + QQ_DEPTH + "def _spec_four_straight_board_without_top(",
            "strategy: depth gate helpers added",
        )
    if "qq_plays_as_small_pair(snapshot):" not in t:
        t = sub(
            t,
            r"^    if snapshot\.street == \"preflop\":\n        sb_complete = _decide_sb_limped_cheap_complete\(snapshot\)$",
            "    if snapshot.street == \"preflop\":\n"
            "        if qq_plays_as_small_pair(snapshot):\n"
            "            return _decide_small_pair_preflop(snapshot)\n"
            "        sb_complete = _decide_sb_limped_cheap_complete(snapshot)",
            "strategy: deep QQ preflop goes to the set-mine line",
            flags=re.M,
        )
        t = sub(
            t,
            r"^    if bucket == HandBucket\.PREMIUM_PAIR:\n        return _decide_premium_postflop\(snapshot\)$",
            "    if bucket == HandBucket.PREMIUM_PAIR:\n"
            "        if qq_plays_as_small_pair(snapshot):\n"
            "            return _decide_small_pair_postflop(snapshot)\n"
            "        return _decide_premium_postflop(snapshot)",
            "strategy: deep QQ postflop goes to the small-pair line",
            flags=re.M,
        )
    texts[STRATEGY] = t

    # --- 3. team: QQ premium again, depth-gated -------------------------
    t = texts[TEAM]
    t = sub(
        t,
        r"^PREMIUM_KEYS = .*$",
        "PREMIUM_KEYS = frozenset(RANK_ORDER)  # QQ leaves this tier past 100bb",
        "team: PREMIUM_KEYS is RANK_ORDER",
        flags=re.M,
    )
    if "def _qq_deep(" not in t:
        t = sub(
            t,
            r"\ndef _role_for_hand\(",
            "\ndef _qq_deep(snapshot: HandSnapshot) -> bool:\n"
            "    \"\"\"Any live stack past 100bb, where QQ stops being premium.\"\"\"\n"
            "    from src.decision.pairs_ak_strategy import qq_deep_stack\n\n"
            "    return qq_deep_stack(snapshot)\n\n\n"
            "def _role_for_hand(",
            "team: _qq_deep helper added",
        )
    if "hero_key_pre" not in t:
        t = sub(
            t,
            r"^    premium_hand = hole_cards_key\(snapshot\.hero_hole_cards\) in PREMIUM_KEYS$",
            "    hero_key_pre = hole_cards_key(snapshot.hero_hole_cards)\n"
            "    premium_hand = hero_key_pre in PREMIUM_KEYS and not (\n"
            "        hero_key_pre == \"QQ\" and _qq_deep(snapshot)\n"
            "    )",
            "team: deep QQ is not a premium hero hand",
            flags=re.M,
        )
    if "peer_key_pre" not in t:
        t = sub(
            t,
            r"^    peer_premium = hole_cards_key\(peer\) in PREMIUM_KEYS$",
            "    peer_key_pre = hole_cards_key(peer)\n"
            "    peer_premium = peer_key_pre in PREMIUM_KEYS and not (\n"
            "        peer_key_pre == \"QQ\" and _qq_deep(snapshot)\n"
            "    )",
            "team: deep QQ is not a premium partner hand",
            flags=re.M,
        )
    if '("AA", "KK", "QQ")' not in t:
        t = t.replace('("AA", "KK")', '("AA", "KK", "QQ")', 1)
        CHANGES.append("team: 4-bet call list covers QQ")
    if "hero_key in PREMIUM_KEYS and not" not in t:
        t = sub(
            t,
            r"^    if not _is_pocket_pair\(hero_key\) or hero_key in PREMIUM_KEYS:$",
            "    if not _is_pocket_pair(hero_key) or (\n"
            "        hero_key in PREMIUM_KEYS and not (hero_key == \"QQ\" and _qq_deep(snapshot))\n"
            "    ):",
            "team: blocked-pair fold also covers deep QQ",
            flags=re.M,
        )
    if "def _postflop_qq_vs_ak(" not in t:
        t = sub(
            t,
            r"\ndef _max_other_bet\(",
            "\n" + QQ_VS_AK + "def _max_other_bet(",
            "team: _postflop_qq_vs_ak restored",
        )
    if "special = _postflop_qq_vs_ak" in t:
        if "not _qq_deep(pool_snap):" not in t:
            t = sub(
                t,
                r"^            if peer is not None:\n                special = _postflop_qq_vs_ak",
                "            if peer is not None and not _qq_deep(pool_snap):\n"
                "                special = _postflop_qq_vs_ak",
                "team: qq-vs-ak call site depth-gated",
                flags=re.M,
            )
    else:
        t = sub(
            t,
            r"^            if peer is not None:\n                draw = _draw_blocked_override\(pool_snap, peer, team\)$",
            "            if peer is not None and not _qq_deep(pool_snap):\n"
            "                special = _postflop_qq_vs_ak(pool_snap, peer)\n"
            "                if special is not None:\n"
            "                    return special\n"
            "                draw = _draw_blocked_override(pool_snap, peer, team)",
            "team: qq-vs-ak call site restored and depth-gated",
            flags=re.M,
        )
    if "call_ak_vs_qq" not in t:
        t = sub(
            t,
            r"^    if raiser == partner\.anchor:\n        return Action\(ActionKind\.FOLD, f\"\{role_reason\}_fold_to_3bet\"\)$",
            "    if raiser == partner.anchor:\n"
            "        if (\n"
            "            hole_cards_key(snapshot.hero_hole_cards) in (\"AKs\", \"AKo\")\n"
            "            and peer is not None\n"
            "            and hole_cards_key(peer) == \"QQ\"\n"
            "        ):\n"
            "            return Action(ActionKind.CALL, f\"{role_reason}_call_ak_vs_qq\")\n"
            "        return Action(ActionKind.FOLD, f\"{role_reason}_fold_to_3bet\")",
            "team: aggressor AK-vs-QQ call restored",
            flags=re.M,
        )
    if "KK+" in t:
        t = t.replace("KK+", "QQ+")
        CHANGES.append("team: docstrings QQ+")
    texts[TEAM] = t

    # --- 4. compile everything before writing a byte --------------------
    for path, text in texts.items():
        tmp = path.parent / (path.name + ".qqtmp.py")
        tmp.write_text(text, encoding="utf-8")
        try:
            py_compile.compile(str(tmp), doraise=True)
        except py_compile.PyCompileError as exc:
            tmp.unlink()
            raise SystemExit(f"compile failed for {path.name}:\n{exc}")
        tmp.unlink()
    for path, text in texts.items():
        path.write_text(text, encoding="utf-8")

    current = QQ_TEST.read_text(encoding="utf-8") if QQ_TEST.is_file() else ""
    if current != QQ_TEST_SRC:
        QQ_TEST.write_text(QQ_TEST_SRC, encoding="utf-8")
        CHANGES.append("tests: test_qq_small_pair.py written")

    print("\n".join(f"  ok  {c}" for c in CHANGES) or "  (no changes)")
    for miss in MISSES:
        print(f"  ??  {miss}")

    print("\nQQ references left in src/:")
    for path in sorted((ROOT / "src").rglob("*.py")):
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if '"QQ"' in line or "'QQ'" in line:
                print(f"  {path.relative_to(ROOT)}:{i}: {line.strip()}")

    print("\n--- pytest ---")
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=ROOT,
    )
    raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
