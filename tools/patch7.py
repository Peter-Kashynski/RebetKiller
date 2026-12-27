from pathlib import Path


def sub(path, old, new):
    p = Path(path)
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    old, new = old.replace("\n", nl), new.replace("\n", nl)
    if s.count(old) != 1:
        raise SystemExit(f"anchor {s.count(old)}x: {old[:60]!r}")
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("ok")


M = "src/decision/team_preflop.py"

sub(M,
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
    '        return "aggressor", "team_aggressor"',
    "    premium_hand = hole_cards_key(snapshot.hero_hole_cards) in PREMIUM_KEYS\n"
    "    if peer is None:\n"
    '        return None, "team_wait_peer"\n'
    "    peer_premium = hole_cards_key(peer) in PREMIUM_KEYS\n"
    "    if not (team.force_premium or premium_hand or peer_premium):\n"
    '        return None, "team_no_premium"\n'
    "    if team.force_premium or (premium_hand and peer_premium):\n"
    "        hero_score = _score(snapshot.hero_hole_cards)\n"
    "        peer_score = _score(peer)\n"
    "        if hero_score == peer_score:\n"
    '            hero_premium = _acted_first(snapshot, partner, bb) != "partner"\n'
    "        else:\n"
    "            hero_premium = hero_score > peer_score\n"
    "        if not hero_premium:\n"
    '            return "aggressor", "team_aggressor_lower"\n'
    "    elif not premium_hand:\n"
    '        return "aggressor", "team_aggressor_partner_premium"')