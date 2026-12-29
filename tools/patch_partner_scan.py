import pathlib
p = pathlib.Path("src/decision/team_preflop.py")
s = p.read_text(encoding="utf-8")
edits = [
 (
  "        seat = snapshot.seats.get(anchor)\n        if seat is None or not seat.occupied or seat.folded:\n            continue\n",
  "        seat = snapshot.seats.get(anchor)\n        if seat is None or not seat.occupied:\n            continue\n",
 ),
 (
  "    if seat is not None and seat.occupied and not seat.folded:\n        if not named or _name_matches(seat, team):\n            return seat\n",
  "    if seat is not None and seat.occupied:\n        if not named or _name_matches(seat, team):\n            return seat\n",
 ),
 (
  '    partner = _partner_seat(snapshot, team)\n    if partner is None:\n        return _fallback(snapshot, fallback, "team_no_partner")\n    if partner.folded:\n        return _fallback(snapshot, fallback, "team_partner_folded")\n',
  '    partner = _partner_seat(snapshot, team)\n    if partner is None and peer is None:\n        return _fallback(snapshot, fallback, "team_no_partner")\n    if partner is None:\n        partner = SeatSnapshot(anchor="0", occupied=True)\n    if partner.folded and peer is None:\n        return _fallback(snapshot, fallback, "team_partner_folded")\n',
 ),
]
for old, new in edits:
    n = s.count(old)
    print("count", n, "->", old.strip().splitlines()[0][:60])
    if n != 1:
        raise SystemExit("anchor count %d for %r" % (n, old[:50]))
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8", newline="\n")
print("written", len(s))
