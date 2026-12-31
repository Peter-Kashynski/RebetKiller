"""Idempotently install the AQ depth + seat-call rules."""

from pathlib import Path

p = Path("src/decision/pairs_ak_strategy.py")
s = p.read_text(encoding="utf-8")
done = []

if "AQ_DEEP_STACK_BB" not in s:
    anchor = "_last_partner_anchor: str | None = None\n"
    assert s.count(anchor) == 1, f"depth anchor {s.count(anchor)}"
    block = '''AQ_DEEP_STACK_BB = 100.0


def _any_deep_stack(snapshot: HandSnapshot) -> bool:
    """Any live seat, hero included, deeper than AQ_DEEP_STACK_BB.

    Folded deep stacks do not count: once they are gone the hand is back to a
    100bb game. A table capped at 100bb never trips this at all.
    """
    bb = infer_bb_size(snapshot) or 1.0
    if bb <= 0.01:
        return False
    for seat in snapshot.seats.values():
        if not seat.occupied or seat.folded:
            continue
        if seat.stack is None:
            continue
        if seat.stack / bb > AQ_DEEP_STACK_BB + 0.05:
            return True
    return False


def aq_preflop_override(snapshot: HandSnapshot) -> Action | None:
    """AQo open-folds deep; AQs takes the suited-connector call line."""
    if snapshot.street != "preflop":
        return None
    key = hole_cards_key(snapshot.hero_hole_cards)
    if key == "AQo":
        if not _any_deep_stack(snapshot):
            return None
        if _facing_bet(snapshot):
            return Action(ActionKind.FOLD, "aqo_deep_fold")
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, "aqo_deep_check")
        return Action(ActionKind.FOLD, "aqo_deep_fold")
    if key == "AQs":
        return _decide_passive_speculative_preflop(
            snapshot,
            call_ok=suited_connector_preflop_call_ok,
            prefix="aqs_connector",
        )
    return None


'''
    s = s.replace(anchor, block + anchor)
    done.append("depth block")

if "_aq_seat_call_spot" not in s:
    anchor = "def aq_preflop_override(snapshot: HandSnapshot) -> Action | None:\n"
    assert s.count(anchor) == 1, f"seat anchor {s.count(anchor)}"
    block = '''def _single_min_open(snapshot: HandSnapshot, bb: float) -> bool:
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
    """SB/BTN facing limps or a lone min open - the seat's cheap-call spot.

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
    s = s.replace(anchor, block + anchor)
    done.append("seat block")

if 'if key not in ("AQo", "AQs"):' not in s:
    head = '''    key = hole_cards_key(snapshot.hero_hole_cards)
    if key == "AQo":
'''
    assert s.count(head) == 1, f"head anchor {s.count(head)}"
    s = s.replace(
        head,
        '''    key = hole_cards_key(snapshot.hero_hole_cards)
    if key not in ("AQo", "AQs"):
        return None
    if _aq_seat_call_spot(snapshot) and _facing_bet(snapshot):
        return Action(ActionKind.CALL, f"{key.lower()}_seat_limp_call")
    if key == "AQo":
''',
    )
    done.append("seat branch")

if "aq = aq_preflop_override(snapshot)" not in s:
    guard = '''    if len(snapshot.hero_hole_cards) < 2:
        return Action(ActionKind.NONE, "unknown_hole_cards")
'''
    assert s.count(guard) == 1, f"call anchor {s.count(guard)}"
    s = s.replace(
        guard,
        guard
        + """
    aq = aq_preflop_override(snapshot)
    if aq is not None:
        return aq
""",
    )
    done.append("base call site")

p.write_text(s, encoding="utf-8", newline="")
print("strategy:", ", ".join(done) if done else "already current")

q = Path("src/decision/team_preflop.py")
t = q.read_text(encoding="utf-8")
if "aq_preflop_override" not in t:
    anchor = '''    if not _hero_name_ok(snapshot, team):
        return _fallback(snapshot, fallback, "team_hero_name_mismatch")
'''
    assert t.count(anchor) == 1, f"team anchor {t.count(anchor)}"
    t = t.replace(
        anchor,
        anchor
        + """
    from src.decision.pairs_ak_strategy import aq_preflop_override

    aq = aq_preflop_override(snapshot)
    if aq is not None:
        return aq
""",
    )
    q.write_text(t, encoding="utf-8", newline="")
    print("team: call site")
else:
    print("team: already current")