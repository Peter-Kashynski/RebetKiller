from pathlib import Path


def sub(path, old, new):
    p = Path(path)
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    old, new = old.replace("\n", nl), new.replace("\n", nl)
    if s.count(old) != 1:
        raise SystemExit(f"anchor {s.count(old)}x: {old[:60]!r}")
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("ok", old.splitlines()[0][:44])


M = "src/decision/team_preflop.py"

sub(M, 'PREMIUM_KEYS = frozenset({"AA", "KK", "QQ"})',
    'RANK_ORDER = {"AA": 5, "KK": 4, "QQ": 3, "AKs": 2, "AKo": 1}\n'
    "PREMIUM_KEYS = frozenset(RANK_ORDER)")

sub(M, 'Role = Literal["aggressor", "premium"]',
    'Role = Literal["aggressor", "premium", "continue", "fold"]')

sub(M,
    "def _score(cards: list[str]) -> tuple[int, int]:\n"
    "    from src.poker.hand_strength import card_rank\n\n"
    "    ranks = sorted((card_rank(c) or 0 for c in cards[:2]), reverse=True)\n"
    "    if len(ranks) < 2:\n"
    "        return (0, 0)\n"
    "    return (ranks[0], ranks[1])",
    "def _score(cards: list[str]) -> int:\n"
    '    return RANK_ORDER.get(hole_cards_key(cards) or "", 0)')

sub(M,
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
    '        return "aggressor", "team_aggressor"\n'
    "    if _hero_raised(snapshot, bb):\n"
    '        return None, "team_premium_already_raised"',
    "    premium_hand = hole_cards_key(snapshot.hero_hole_cards) in PREMIUM_KEYS\n"
    "    both_premium = (\n"
    "        premium_hand and peer is not None and hole_cards_key(peer) in PREMIUM_KEYS\n"
    "    )\n"
    "    if team.force_premium or both_premium:\n"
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
    '        return "aggressor", "team_aggressor"\n'
    "    if _hero_raised(snapshot, bb):\n"
    '        if premium_hand and hole_cards_key(snapshot.hero_hole_cards) in (\n'
    '            "AA", "KK", "QQ"\n'
    "        ):\n"
    '            return "continue", "team_premium_4bet_call"\n'
    '        return "fold", "team_premium_4bet_fold_ak"')

sub(M,
    "def _aggressor(\n",
    '''def _postflop_qq_vs_ak(snapshot: HandSnapshot, peer: list[str]) -> Action | None:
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


def _aggressor(
''')

sub(M,
    "    role_reason: str,\n) -> Action:\n"
    "    if raiser == partner.anchor:\n"
    '        return Action(ActionKind.FOLD, f"{role_reason}_fold_to_3bet")',
    "    role_reason: str,\n    peer: list[str] | None = None,\n) -> Action:\n"
    "    if raiser == partner.anchor:\n"
    "        if (\n"
    '            hole_cards_key(snapshot.hero_hole_cards) in ("AKs", "AKo")\n'
    "            and peer is not None\n"
    '            and hole_cards_key(peer) == "QQ"\n'
    "        ):\n"
    '            return Action(ActionKind.CALL, f"{role_reason}_call_ak_vs_qq")\n'
    '        return Action(ActionKind.FOLD, f"{role_reason}_fold_to_3bet")')

sub(M,
    "    if not is_preflop_spot(snapshot):\n"
    '        return _fallback(snapshot, fallback, "team_postflop")\n'
    "    if len(snapshot.hero_hole_cards) < 2:\n"
    '        return Action(ActionKind.NONE, "team_unknown_hole_cards")',
    "    if len(snapshot.hero_hole_cards) < 2:\n"
    '        return Action(ActionKind.NONE, "team_unknown_hole_cards")\n'
    "    if peer is None:\n"
    "        from src.team.sync import read_peer\n\n"
    "        peer = read_peer(team.partner_username)\n"
    "    if not is_preflop_spot(snapshot):\n"
    "        post_partner = _partner_seat(snapshot, team)\n"
    "        if post_partner is not None and not post_partner.folded and peer is not None:\n"
    "            special = _postflop_qq_vs_ak(snapshot, peer)\n"
    "            if special is not None:\n"
    "                return special\n"
    '        return _fallback(snapshot, fallback, "team_postflop")')

sub(M,
    '    if role == "aggressor":\n'
    "        return _aggressor(snapshot, partner, raiser, bb, team, role_reason)",
    '    if role == "continue":\n'
    "        return Action(ActionKind.CALL, role_reason)\n"
    '    if role == "fold":\n'
    "        return Action(ActionKind.FOLD, role_reason)\n"
    '    if role == "aggressor":\n'
    "        return _aggressor(snapshot, partner, raiser, bb, team, role_reason, peer)")

sub("src/main.py",
    "            strategy in TEAM_ACCOUNTS\n"
    "            and is_preflop_spot(snap)\n"
    "            and len(snap.hero_hole_cards) >= 2",
    "            strategy in TEAM_ACCOUNTS\n"
    "            and len(snap.hero_hole_cards) >= 2")