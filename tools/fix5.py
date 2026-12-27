from pathlib import Path


def sub(path, old, new):
    p = Path(path)
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    old, new = old.replace("\n", nl), new.replace("\n", nl)
    if s.count(old) != 1:
        raise SystemExit(f"anchor {s.count(old)}x: {old[:50]!r}")
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("ok")


M = "src/decision/team_preflop.py"

sub(
    M,
    "def _role_for_hand(",
    "def _raise_tiers(snapshot: HandSnapshot, bb: float) -> int:\n"
    "    from src.poker.position_8max import preflop_raise_tiers\n\n"
    "    return len(preflop_raise_tiers(snapshot, bb_size=bb))\n"
    "\n"
    "\n"
    "def _role_for_hand(",
)

sub(M, "    if team.force_premium:", "    hero_premium = True\n    if team.force_premium:")

sub(
    M,
    "    if _hero_raised(snapshot, bb):",
    "    if hero_premium and _hero_raised(snapshot, bb) and _raise_tiers(snapshot, bb) >= 3:",
)

sub(
    M,
    '        return "premium", "team_premium_3bet"',
    '        return ("premium" if hero_premium else "aggressor"), "team_premium_3bet"',
)