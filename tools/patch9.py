import json
from pathlib import Path


def sub(path, old, new):
    p = Path(path)
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    old, new = old.replace("\n", nl), new.replace("\n", nl)
    if s.count(old) != 1:
        raise SystemExit(f"{path}: anchor {s.count(old)}x: {old[:60]!r}")
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("ok", path)


M = "src/decision/team_preflop.py"

sub(M, "    open_to_bb: float = 4.0", "    open_to_bb: float = 4.0\n    fold_to_open_bb: float = 3.0")

sub(
    M,
    "            open_to_bb=float(data.get(\"open_to_bb\", 4.0)),",
    "            open_to_bb=float(data.get(\"open_to_bb\", 4.0)),\n"
    "            fold_to_open_bb=float(data.get(\"fold_to_open_bb\", 3.0)),",
)

sub(
    M,
    "def _aggressor(\n",
    'def _max_other_bet(snapshot: HandSnapshot, partner: SeatSnapshot) -> float:\n'
    '    """Largest wager from anyone other than hero and the partner."""\n'
    "    best = 0.0\n"
    "    for seat in snapshot.seats.values():\n"
    "        if not seat.occupied or seat.folded or seat.is_hero:\n"
    "            continue\n"
    "        if seat.anchor == partner.anchor:\n"
    "            continue\n"
    "        best = max(best, seat.street_bet or 0.0)\n"
    "    return best\n"
    "\n"
    "\n"
    "def _aggressor(\n",
)

sub(
    M,
    "    if _partner_at_bb(partner, bb):\n"
    '        return Action(ActionKind.FOLD, f"{role_reason}_fold_to_raise")\n'
    '    return _raise_pct(snapshot, team.squeeze_pct_pot, f"{role_reason}_squeeze_{raiser}")',
    "    if _partner_at_bb(partner, bb):\n"
    '        return Action(ActionKind.FOLD, f"{role_reason}_fold_to_raise")\n'
    "    if _max_other_bet(snapshot, partner) >= bb * team.fold_to_open_bb - 0.01:\n"
    '        return Action(ActionKind.FOLD, f"{role_reason}_fold_to_open")\n'
    '    return _raise_pct(snapshot, team.squeeze_pct_pot, f"{role_reason}_squeeze_{raiser}")',
)

cp = Path("config/team/team.json")
cfg = json.loads(cp.read_text(encoding="utf-8-sig"))
cfg["fold_to_open_bb"] = 3.0
cp.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
print("ok config/team/team.json")