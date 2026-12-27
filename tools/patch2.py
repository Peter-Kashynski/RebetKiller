from pathlib import Path


def sub(path, old, new):
    p = Path(path)
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    old = old.replace("\n", nl)
    new = new.replace("\n", nl)
    if s.count(old) != 1:
        raise SystemExit(f"{path}: anchor {s.count(old)}x: {old[:50]!r}")
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("ok", path, "->", new.splitlines()[0][:40])


M = "src/decision/team_preflop.py"

sub(
    M,
    "def _role_for_hand(\n",
    '''def _score(cards: list[str]) -> tuple[int, int]:
    from src.poker.hand_strength import card_rank

    ranks = sorted((card_rank(c) or 0 for c in cards[:2]), reverse=True)
    if len(ranks) < 2:
        return (0, 0)
    return (ranks[0], ranks[1])


def _acted_first(snapshot: HandSnapshot, partner: SeatSnapshot, bb: float) -> str:
    """Who acts first of the two: 'hero' or 'partner'."""
    hero = _hero_seat(snapshot)
    hb = (hero.street_bet or 0.0) if hero is not None else 0.0
    pb = partner.street_bet or 0.0
    if pb > bb + 0.02:
        return "partner"
    if hb > bb + 0.02:
        return "hero"
    from src.poker.position_8max import hero_is_big_blind_preflop

    if hero_is_big_blind_preflop(snapshot, None):
        return "partner"
    if hb > 0.05 and abs(hb - bb / 2.0) <= 0.03:
        return "hero"
    if pb >= bb - 0.03:
        return "partner"
    return "hero"


def _role_for_hand(
''',
)

sub(
    M,
    "    team: TeamConfig,\n) -> tuple[Role | None, str]:\n"
    '    """Role from hero\'s own cards and the partner\'s action. None = normal rules."""\n'
    "    premium_hand = hole_cards_key(snapshot.hero_hole_cards) in PREMIUM_KEYS\n"
    "    if not premium_hand and not team.force_premium:\n"
    '        return "aggressor", "team_aggressor"\n',
    "    team: TeamConfig,\n    peer: list[str] | None = None,\n) -> tuple[Role | None, str]:\n"
    '    """Role from hand strength (card mode) or from QQ+ (normal mode)."""\n'
    "    premium_hand = hole_cards_key(snapshot.hero_hole_cards) in PREMIUM_KEYS\n"
    "    if team.force_premium:\n"
    "        if peer is None:\n"
    "            from src.team.sync import read_peer\n\n"
    "            peer = read_peer(team.partner_username)\n"
    "        if peer is None:\n"
    '            return None, "team_wait_peer"\n'
    "        hero_score = _score(snapshot.hero_hole_cards)\n"
    "        peer_score = _score(peer)\n"
    "        if hero_score == peer_score:\n"
    '            hero_premium = _acted_first(snapshot, partner, bb) != "partner"\n'
    "        else:\n"
    "            hero_premium = hero_score > peer_score\n"
    "        if not hero_premium:\n"
    '            return "aggressor", "team_aggressor_lower"\n'
    "    elif not premium_hand:\n"
    '        return "aggressor", "team_aggressor"\n',
)

sub(
    M,
    '        return "premium", ("team_premium" if premium_hand else "team_premium_forced")',
    '        return "premium", ("team_premium" if premium_hand else "team_premium_stronger")',
)

sub(
    M,
    "    fallback: Fallback = None,\n) -> Action:",
    "    fallback: Fallback = None,\n    peer: list[str] | None = None,\n) -> Action:",
)

sub(
    M,
    "    role, role_reason = _role_for_hand(snapshot, partner, raiser, bb, team)",
    "    role, role_reason = _role_for_hand(snapshot, partner, raiser, bb, team, peer)",
)

sub(
    M,
    "    if role is None:\n        return _fallback(snapshot, fallback, role_reason)",
    "    if role is None:\n"
    '        if role_reason == "team_wait_peer":\n'
    '            return Action(ActionKind.NONE, "team_wait_peer")\n'
    "        return _fallback(snapshot, fallback, role_reason)",
)

sub(
    "src/main.py",
    "        top_up_paused = False",
    "        if (\n"
    "            strategy in TEAM_ACCOUNTS\n"
    "            and is_preflop_spot(snap)\n"
    "            and len(snap.hero_hole_cards) >= 2\n"
    "        ):\n"
    "            from src.team.sync import publish\n\n"
    "            publish(team_cfg.account, snap.hero_hole_cards)\n\n"
    "        top_up_paused = False",
)