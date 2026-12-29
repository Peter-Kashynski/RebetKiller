import pathlib
p = pathlib.Path("src/decision/team_preflop.py")
s = p.read_text(encoding="utf-8")
o = "    cap = bb * team.aa_short_caller_bb\n    for seat in snapshot.seats.values():\n        if not seat.occupied or seat.folded or seat.is_hero:\n            continue\n        if seat.anchor == partner.anchor:\n            continue\n        if (seat.street_bet or 0.0) <= bb + 0.02:\n            continue\n        if seat.stack is None or seat.stack > cap + 0.05:\n            return base\n    return team.aa_short_caller_pct_pot\n"
n = "    cap = bb * team.aa_short_caller_bb\n    callers = 0\n    for seat in snapshot.seats.values():\n        if not seat.occupied or seat.folded or seat.is_hero:\n            continue\n        if seat.anchor == partner.anchor:\n            continue\n        if (seat.street_bet or 0.0) <= bb + 0.02:\n            continue\n        callers += 1\n        if seat.stack is None or seat.stack > cap + 0.05:\n            return base\n    if callers == 0:\n        return base\n    return team.aa_short_caller_pct_pot\n"
print(s.count(o))
assert s.count(o) == 1
p.write_text(s.replace(o, n), encoding="utf-8", newline="\n")
print("ok")
