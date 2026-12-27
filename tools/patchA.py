import json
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
    "    premium_reraise_pct_pot: int = 75",
    "    premium_reraise_pct_pot: int = 75\n"
    "    pair_implied_odds: float = 12.0\n"
    "    blocked_pair_odds: float = 25.0",
)

sub(
    M,
    '            premium_reraise_pct_pot=int(data.get("premium_reraise_pct_pot", 75)),',
    '            premium_reraise_pct_pot=int(data.get("premium_reraise_pct_pot", 75)),\n'
    '            pair_implied_odds=float(data.get("pair_implied_odds", 12.0)),\n'
    '            blocked_pair_odds=float(data.get("blocked_pair_odds", 25.0)),',
)

sub(
    M,
    "def _role_for_hand(",
    "def _rank_of(card: str) -> int | None:\n"
    "    from src.poker.hand_strength import card_rank\n\n"
    "    return card_rank(card)\n"
    "\n"
    "\n"
    "def _is_pocket_pair(key: str | None) -> bool:\n"
    "    return bool(key) and len(key) == 2 and key[0] == key[1]\n"
    "\n"
    "\n"
    "def _pair_blocked_override(\n"
    "    snapshot: HandSnapshot, peer: list[str] | None, team: TeamConfig\n"
    ") -> Action | None:\n"
    '    """Fold small pairs whose set odds the partner has cut. None = normal rules."""\n'
    '    if snapshot.street != "preflop" or peer is None:\n'
    "        return None\n"
    "    hero_key = hole_cards_key(snapshot.hero_hole_cards)\n"
    "    if not _is_pocket_pair(hero_key) or hero_key in PREMIUM_KEYS:\n"
    "        return None\n"
    "    peer_key = hole_cards_key(peer)\n"
    "    if peer_key == hero_key:\n"
    '        return Action(ActionKind.FOLD, f"team_same_pair_{hero_key}")\n'
    "    hero_rank = _rank_of(snapshot.hero_hole_cards[0])\n"
    "    if hero_rank is None or not any(_rank_of(c) == hero_rank for c in peer):\n"
    "        return None\n"
    "    to_call = snapshot.to_call or 0.0\n"
    "    if to_call <= 0.01:\n"
    "        return None\n"
    "    from src.decision.pairs_ak_strategy import _implied_win_pool\n\n"
    "    need = to_call * team.blocked_pair_odds\n"
    "    if need <= _implied_win_pool(snapshot, to_call) + 0.05:\n"
    "        return None\n"
    '    return Action(ActionKind.FOLD, f"team_pair_blocked_{hero_key}")\n'
    "\n"
    "\n"
    "def _role_for_hand(",
)

sub(M, "    if team.force_premium or (premium_hand and peer_premium):", "    if team.force_premium:")

sub(
    M,
    "    elif not premium_hand:",
    "    elif premium_hand and peer_premium:\n"
    '        if _acted_first(snapshot, partner, bb) == "hero":\n'
    '            return "aggressor", "team_aggressor_both_premium"\n'
    "    elif not premium_hand:",
)

sub(
    M,
    "        return _fallback(snapshot, fallback, role_reason)",
    "        override = _pair_blocked_override(snapshot, peer, team)\n"
    "        if override is not None:\n"
    "            return override\n"
    "        return _fallback(snapshot, fallback, role_reason)",
)

cp = Path("config/team/team.json")
cfg = json.loads(cp.read_text(encoding="utf-8-sig"))
cfg["pair_implied_odds"] = 12.0
cfg["blocked_pair_odds"] = 25.0
cp.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
print("ok config")