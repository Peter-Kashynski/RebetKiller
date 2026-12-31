from pathlib import Path

p = Path("src/state/hand_state.py")
s = p.read_text(encoding="utf-8")
anchor = "    preflop_raiser_anchor: str | None = None\n"
assert s.count(anchor) == 1, f"field anchor {s.count(anchor)}"
s = s.replace(
    anchor,
    anchor + "    # Seat of our team partner this frame; None when not seated.\n"
    "    partner_anchor: str | None = None\n",
)
p.write_text(s, encoding="utf-8", newline="")
print("patched src/state/hand_state.py")

q = Path("src/decision/pairs_ak_strategy.py")
t = q.read_text(encoding="utf-8")

imp = "from src.state.seat_state import SeatSnapshot\n"
assert t.count(imp) == 1, f"import anchor {t.count(imp)}"
t = t.replace(imp, imp + "from src.team.partner import resolve_partner_anchor\n")

old_pool = '''def _implied_win_pool(snapshot: HandSnapshot, to_call: float) -> float:
    """Pot + our call + all non-folded opponents' stacks (not only current bettors)."""
    return _pot(snapshot) + to_call + _sum_stacks_not_folded(snapshot)
'''
new_pool = '''def _implied_win_pool(snapshot: HandSnapshot, to_call: float) -> float:
    """Pot + call + the aggressor's stack + half of everyone else still in.

    Only the aggressor is counted at full stack. Anyone yet to act can fold, and
    anyone who already called is unlikely to add more, so both are halved. A
    team partner's stack is excluded: those chips come back to us.
    """
    pool = _pot(snapshot) + to_call
    partner = snapshot.partner_anchor
    live = [
        seat
        for anchor, seat in snapshot.seats.items()
        if not seat.folded and not seat.is_hero and anchor != partner
    ]
    if not live:
        return pool
    aggressor = max(live, key=lambda seat: seat.street_bet or 0.0)
    for seat in live:
        stack = seat.stack or 0.0
        pool += stack if seat is aggressor else stack * 0.5
    return pool
'''
if old_pool in t:
    t = t.replace(old_pool, new_pool)
else:
    stale = '    partner = getattr(snapshot, "partner_anchor", None)\n'
    assert t.count(stale) == 1, f"pool already patched but anchor line {t.count(stale)}"
    t = t.replace(stale, "    partner = snapshot.partner_anchor\n")

entry = '''def decide_pairs_ak_strategy(snapshot: HandSnapshot) -> Action:
    action = _bet_after_checked_through(
'''
assert t.count(entry) == 1, f"entry anchor {t.count(entry)}"
t = t.replace(
    entry,
    '''_last_partner_anchor: str | None = None


def _stamp_partner_anchor(snapshot: HandSnapshot) -> None:
    global _last_partner_anchor
    anchor = resolve_partner_anchor(snapshot)
    snapshot.partner_anchor = anchor
    if anchor != _last_partner_anchor:
        _last_partner_anchor = anchor
        print(f"Partner seat: {anchor or 'not seated'}")


def decide_pairs_ak_strategy(snapshot: HandSnapshot) -> Action:
    _stamp_partner_anchor(snapshot)
    action = _bet_after_checked_through(
''',
)

q.write_text(t, encoding="utf-8", newline="")
print("patched src/decision/pairs_ak_strategy.py")