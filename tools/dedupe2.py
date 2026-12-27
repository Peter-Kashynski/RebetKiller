from pathlib import Path

p = Path("src/decision/team_preflop.py")
s = p.read_text(encoding="utf-8")
nl = "\r\n" if "\r\n" in s else "\n"

block = (
    "def _max_other_bet(snapshot: HandSnapshot, partner: SeatSnapshot) -> float:\n"
    '    """Largest wager from anyone other than hero and the partner."""\n'
    "    best = 0.0\n"
    "    for seat in snapshot.seats.values():\n"
    "        if not seat.occupied or seat.folded or seat.is_hero:\n"
    "            continue\n"
    "        if seat.anchor == partner.anchor:\n"
    "            continue\n"
    "        best = max(best, seat.street_bet or 0.0)\n"
    "    return best\n"
).replace("\n", nl)

dup_if = (
    "    if _max_other_bet(snapshot, partner) >= bb * team.fold_to_open_bb - 0.01:\n"
    '        return Action(ActionKind.FOLD, f"{role_reason}_fold_to_open")\n'
).replace("\n", nl)

before = s
s = s.replace(block + nl + block, block, 1)
s = s.replace(dup_if + dup_if, dup_if, 1)
p.write_text(s, encoding="utf-8")
print("changed" if s != before else "nothing changed")