import pathlib
p = pathlib.Path("src/decision/team_preflop.py")
s = p.read_text(encoding="utf-8")
edits = []

edits.append((
 "    premium_reraise_pct_pot: int = 75\n",
 "    premium_reraise_pct_pot: int = 75\n    aa_short_caller_bb: float = 100.0\n    aa_short_caller_pct_pot: int = 50\n",
))
edits.append((
 "            premium_reraise_pct_pot=int(data.get(\"premium_reraise_pct_pot\", 75)),\n",
 "            premium_reraise_pct_pot=int(data.get(\"premium_reraise_pct_pot\", 75)),\n            aa_short_caller_bb=float(data.get(\"aa_short_caller_bb\", 100.0)),\n            aa_short_caller_pct_pot=int(data.get(\"aa_short_caller_pct_pot\", 50)),\n",
))
edits.append((
 "\n\ndef _premium(",
 "\n\ndef _reraise_pct_vs_callers(\n    snapshot: HandSnapshot, partner: SeatSnapshot, bb: float, team: TeamConfig\n) -> int:\n    \"\"\"AA: 50% pot when every caller behind is 100bb or shallower, else 75%.\"\"\"\n    base = team.premium_reraise_pct_pot\n    if bb <= 0 or hole_cards_key(snapshot.hero_hole_cards) != \"AA\":\n        return base\n    cap = bb * team.aa_short_caller_bb\n    for seat in snapshot.seats.values():\n        if not seat.occupied or seat.folded or seat.is_hero:\n            continue\n        if seat.anchor == partner.anchor:\n            continue\n        if (seat.street_bet or 0.0) <= bb + 0.02:\n            continue\n        if seat.stack is None or seat.stack > cap + 0.05:\n            return base\n    return team.aa_short_caller_pct_pot\n\n\ndef _premium(",
))
edits.append((
 "    if raiser == partner.anchor:\n        return _raise_pct(snapshot, team.premium_reraise_pct_pot, f\"{role_reason}_3bet_75\")\n",
 "    if raiser == partner.anchor:\n        bb = infer_bb_size(snapshot) or 0.0\n        pct = _reraise_pct_vs_callers(snapshot, partner, bb, team)\n        return _raise_pct(snapshot, pct, f\"{role_reason}_3bet_{pct}\")\n",
))
for old, new in edits:
    n = s.count(old)
    print("count", n, "->", old.strip().splitlines()[0][:60])
    if n != 1:
        raise SystemExit("anchor count %d for %r" % (n, old[:50]))
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8", newline="\n")
print("written", len(s))
