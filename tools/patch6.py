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
    "    require_partner_name: bool = True",
    "    require_partner_name: bool = True\n    allow_any_offset: bool = True")

sub(M,
    "            require_partner_name=bool(data.get(\"require_partner_name\", True))",
    "            require_partner_name=bool(data.get(\"require_partner_name\", True))\n"
    "            allow_any_offset=bool(data.get(\"allow_any_offset\", True))")

sub(M,
    'def _partner_seat(snapshot: HandSnapshot, team: TeamConfig) -> SeatSnapshot | None:\n'
    '    """Seat at the configured offset, and only if the display name matches."""\n'
    "    hero = _hero_seat(snapshot)\n"
    "    if hero is None:\n"
    "        return None\n"
    "    hero_anchor = _anchor_int(hero.anchor)\n"
    "    if hero_anchor is None:\n"
    "        return None\n"
    "    seq = team.seat_anchors_clockwise\n"
    "    if hero_anchor not in seq:\n"
    "        return None\n"
    "    want = seq[(seq.index(hero_anchor) + team.partner_seat_offset) % len(seq)]\n"
    "    seat = snapshot.seats.get(str(want))\n"
    "    if seat is None or not seat.occupied:\n"
    "        return None\n"
    "    if team.require_partner_name and team.partner_username:\n"
    "        name = (seat.name or \"\").strip().lower()\n"
    "        if not name or name != team.partner_username.strip().lower():\n"
    "            return None\n"
    "    return seat",
    'def _name_matches(seat: SeatSnapshot, team: TeamConfig) -> bool:\n'
    '    name = (seat.name or "").strip().lower()\n'
    '    return bool(name) and name == team.partner_username.strip().lower()\n'
    "\n"
    "\n"
    "def _scan_partner(\n"
    "    snapshot: HandSnapshot, team: TeamConfig, *, exclude: str\n"
    ") -> SeatSnapshot | None:\n"
    '    """Any live seat holding the partner name, nearest the offset first."""\n'
    "    hero_anchor = _anchor_int(exclude)\n"
    "    seq = team.seat_anchors_clockwise\n"
    "    ordered: list[str] = []\n"
    "    if hero_anchor is not None and hero_anchor in seq:\n"
    "        start = seq.index(hero_anchor)\n"
    "        ordered = [str(seq[(start + step) % len(seq)]) for step in range(1, len(seq))]\n"
    "    else:\n"
    "        ordered = [str(a) for a in seq]\n"
    "    for anchor in ordered:\n"
    "        seat = snapshot.seats.get(anchor)\n"
    "        if seat is None or not seat.occupied or seat.folded:\n"
    "            continue\n"
    "        if _name_matches(seat, team):\n"
    "            return seat\n"
    "    return None\n"
    "\n"
    "\n"
    'def _partner_seat(snapshot: HandSnapshot, team: TeamConfig) -> SeatSnapshot | None:\n'
    '    """Partner at the configured offset; any live seat when the offset misses."""\n'
    "    hero = _hero_seat(snapshot)\n"
    "    if hero is None:\n"
    "        return None\n"
    "    hero_anchor = _anchor_int(hero.anchor)\n"
    "    if hero_anchor is None:\n"
    "        return None\n"
    "    seq = team.seat_anchors_clockwise\n"
    "    if hero_anchor not in seq:\n"
    "        return None\n"
    "    want = seq[(seq.index(hero_anchor) + team.partner_seat_offset) % len(seq)]\n"
    "    seat = snapshot.seats.get(str(want))\n"
    "    named = bool(team.partner_username)\n"
    "    if seat is not None and seat.occupied and not seat.folded:\n"
    "        if not named or _name_matches(seat, team):\n"
    "            return seat\n"
    "    if not team.allow_any_offset or not named:\n"
    "        return None\n"
    "    return _scan_partner(snapshot, team, exclude=hero.anchor)")