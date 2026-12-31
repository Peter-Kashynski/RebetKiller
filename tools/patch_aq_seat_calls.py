"""AQ in SB/BTN: limped-to or facing a min open, use the seat call line."""

from pathlib import Path

p = Path("src/decision/pairs_ak_strategy.py")
s = p.read_text(encoding="utf-8")

anchor = "def aq_preflop_override(snapshot: HandSnapshot) -> Action | None:\n"
assert s.count(anchor) == 1, f"insert anchor {s.count(anchor)}"
helpers = '''def _single_min_open(snapshot: HandSnapshot, bb: float) -> bool:
    """Exactly one raise, and it is a min open (<= 2bb)."""
    max_villain = 0.0
    raise_tiers = 0
    seen: set[float] = set()
    for seat in snapshot.seats.values():
        if not seat.occupied or seat.folded or seat.is_hero:
            continue
        bet = seat.street_bet or 0.0
        max_villain = max(max_villain, bet)
        if bet > bb + 0.03:
            rounded = round(bet, 2)
            if rounded not in seen:
                seen.add(rounded)
                raise_tiers += 1
    if max_villain <= bb + 0.03:
        return False
    if raise_tiers >= 2:
        return False
    return max_villain <= bb * 2.0 + 0.08


def _aq_seat_call_spot(snapshot: HandSnapshot) -> bool:
    """SB/BTN facing limps or a lone min open — the seat's cheap-call spot.

    AQ is not special here: these seats already flat the rest of the range, so
    the deep fold and the connector gate both stand down.
    """
    if snapshot.street != "preflop":
        return False
    if (snapshot.to_call or 0.0) <= 0.01:
        return False
    layout = _load_table_layout(snapshot)
    if hero_position_8max_with_fallback(snapshot, layout) not in ("SB", "BTN"):
        return False
    bb = infer_bb_size(snapshot) or 1.0
    if bb <= 0.01:
        return False
    if not voluntary_raise_present(snapshot, bb_size=bb):
        return count_limpers(snapshot, bb_size=bb) >= 1
    return _single_min_open(snapshot, bb)


'''
s = s.replace(anchor, helpers + anchor)

old_head = '''    if snapshot.street != "preflop":
        return None
    key = hole_cards_key(snapshot.hero_hole_cards)
    if key == "AQo":
'''
assert s.count(old_head) == 1, f"head anchor {s.count(old_head)}"
new_head = '''    if snapshot.street != "preflop":
        return None
    key = hole_cards_key(snapshot.hero_hole_cards)
    if key not in ("AQo", "AQs"):
        return None
    if _aq_seat_call_spot(snapshot) and _facing_bet(snapshot):
        return Action(ActionKind.CALL, f"{key.lower()}_seat_limp_call")
    if key == "AQo":
'''
s = s.replace(old_head, new_head)

p.write_text(s, encoding="utf-8", newline="")
print("patched src/decision/pairs_ak_strategy.py")