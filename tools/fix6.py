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
    "    peer_premium = hole_cards_key(peer) in PREMIUM_KEYS",
    "    peer_premium = hole_cards_key(peer) in PREMIUM_KEYS\n"
    "    both_premium = premium_hand and peer_premium",
)

sub(M, "    elif premium_hand and peer_premium:", "    elif both_premium:")

sub(
    M,
    "        if _acted_first(snapshot, partner, bb) == \"hero\":",
    "        if _raise_tiers(snapshot, bb) < 3 and (\n"
    "            _hero_raised(snapshot, bb)\n"
    "            or _acted_first(snapshot, partner, bb) == \"hero\"\n"
    "        ):",
)

sub(
    M,
    "        if _partner_at_bb(partner, bb):",
    "        if _partner_at_bb(partner, bb) and not both_premium:",
)