"""Preflop keeps full stacks; the half-stack discount is a postflop rule."""

from pathlib import Path

p = Path("src/decision/pairs_ak_strategy.py")
s = p.read_text(encoding="utf-8")

old = '''def _implied_win_pool(snapshot: HandSnapshot, to_call: float) -> float:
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
assert s.count(old) == 1, f"pool anchor {s.count(old)}"

new = '''def _implied_win_pool(snapshot: HandSnapshot, to_call: float) -> float:
    """What we can still win: pot, call, and the stacks that can actually pay.

    Postflop only the aggressor counts at full stack. Anyone yet to act can
    fold and anyone who already called is unlikely to add more, so both are
    halved. Preflop nobody folds for one bet, so every stack counts in full.
    A team partner's stack is excluded either way: those chips come back to us.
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
    if snapshot.street == "preflop":
        return pool + sum(seat.stack or 0.0 for seat in live)
    aggressor = max(live, key=lambda seat: seat.street_bet or 0.0)
    for seat in live:
        stack = seat.stack or 0.0
        pool += stack if seat is aggressor else stack * 0.5
    return pool
'''
s = s.replace(old, new)
p.write_text(s, encoding="utf-8", newline="")
print("patched preflop pool")