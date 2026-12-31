"""Count only flush-safe straight outs, and discount unacted stacks in the pool."""

from pathlib import Path

# ---- hand_eval: clean straight outs -------------------------------------
p = Path("src/poker/hand_eval.py")
s = p.read_text(encoding="utf-8")

anchor = """    if straight_total > 0 and flush_o > 0:
        return straight_total + flush_o - straight_flush_draw_overlap_outs(
            hole_cards=hole_cards, board_cards=board_cards
        )
    return straight_total + flush_o
"""
assert s.count(anchor) == 1, f"combo draw anchor {s.count(anchor)}"

helpers = '''

def _flush_risk_suits(
    *, hole_cards: list[str], board_cards: list[str]
) -> set[str]:
    """Suits where a third card on board makes a flush we are not drawing to."""
    on_board = Counter(c.strip()[-1].lower() for c in board_cards if len(c) >= 2)
    in_hole = Counter(c.strip()[-1].lower() for c in hole_cards if len(c) >= 2)
    return {suit for suit, n in on_board.items() if n >= 2 and in_hole.get(suit, 0) < 2}


def speculative_clean_draw_outs(
    *, hole_cards: list[str], board_cards: list[str]
) -> int:
    """Draw outs that do not put a third of a suit on board.

    A straight out of a two-tone suit is a flush for anyone holding that suit,
    so it is not a clean out. Flush outs stay: those are the suit we hold twice.
    """
    dirty = _flush_risk_suits(hole_cards=hole_cards, board_cards=board_cards)
    total = flush_draw_outs(hole_cards=hole_cards, board_cards=board_cards)
    for rank in straight_draw_out_ranks(hole_cards=hole_cards, board_cards=board_cards):
        remaining = _straight_out_cards_remaining(rank, hole_cards, board_cards)
        for suit in dirty:
            if remaining <= 0:
                break
            remaining -= _suit_out_cards_remaining(rank, suit, hole_cards, board_cards)
        total += max(0, remaining)
    return total
'''

s = s.replace(anchor, anchor + helpers)
p.write_text(s, encoding="utf-8", newline="")
print("patched src/poker/hand_eval.py")

# ---- strategy: import it, price with it, and halve unacted stacks --------
q = Path("src/decision/pairs_ak_strategy.py")
t = q.read_text(encoding="utf-8")

imp = "    speculative_combo_draw_outs,\n"
assert t.count(imp) == 1, f"import anchor {t.count(imp)}"
t = t.replace(imp, imp + "    speculative_clean_draw_outs,\n")

gate = """    outs = speculative_combo_draw_outs(hole_cards=hole, board_cards=board)
    if outs <= 0:
        return False
"""
assert t.count(gate) == 1, f"gate anchor {t.count(gate)}"
t = t.replace(
    gate,
    """    if speculative_combo_draw_outs(hole_cards=hole, board_cards=board) <= 0:
        return False
    # Only flush-safe outs are priced; the rest complete a flush for someone.
    outs = speculative_clean_draw_outs(hole_cards=hole, board_cards=board)
    if outs <= 0:
        return False
""",
)

pool_old = '''def _implied_win_pool(snapshot: HandSnapshot, to_call: float) -> float:
    """Pot + our call + all non-folded opponents' stacks (not only current bettors)."""
    return _pot(snapshot) + to_call + _sum_stacks_not_folded(snapshot)
'''
assert t.count(pool_old) == 1, f"pool anchor {t.count(pool_old)}"
pool_new = '''def _implied_win_pool(snapshot: HandSnapshot, to_call: float) -> float:
    """Pot + call + the aggressor's stack + half of everyone else still in.

    Only the aggressor is counted at full stack. Anyone yet to act can fold, and
    anyone who already called is unlikely to add more, so both are halved. A
    team partner's stack is excluded: those chips come back to us.
    """
    pool = _pot(snapshot) + to_call
    partner = getattr(snapshot, "partner_anchor", None)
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
t = t.replace(pool_old, pool_new)

q.write_text(t, encoding="utf-8", newline="")
print("patched src/decision/pairs_ak_strategy.py")