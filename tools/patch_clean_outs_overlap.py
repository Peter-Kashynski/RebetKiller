"""Do not count a straight out twice when it is also a flush out."""

from pathlib import Path

p = Path("src/poker/hand_eval.py")
s = p.read_text(encoding="utf-8")

old = """    dirty = _flush_risk_suits(hole_cards=hole_cards, board_cards=board_cards)
    total = flush_draw_outs(hole_cards=hole_cards, board_cards=board_cards)
    for rank in straight_draw_out_ranks(hole_cards=hole_cards, board_cards=board_cards):
        remaining = _straight_out_cards_remaining(rank, hole_cards, board_cards)
        for suit in dirty:
            if remaining <= 0:
                break
            remaining -= _suit_out_cards_remaining(rank, suit, hole_cards, board_cards)
        total += max(0, remaining)
    return total
"""
assert s.count(old) == 1, f"body anchor {s.count(old)}"

new = """    dirty = _flush_risk_suits(hole_cards=hole_cards, board_cards=board_cards)
    total = flush_draw_outs(hole_cards=hole_cards, board_cards=board_cards)
    # A straight out in our own flush suit is already counted in total.
    flush_suit = hero_suited_suit(hole_cards) if total > 0 else None
    for rank in straight_draw_out_ranks(hole_cards=hole_cards, board_cards=board_cards):
        remaining = _straight_out_cards_remaining(rank, hole_cards, board_cards)
        for suit in dirty:
            if remaining <= 0:
                break
            remaining -= _suit_out_cards_remaining(rank, suit, hole_cards, board_cards)
        if flush_suit is not None and remaining > 0:
            remaining -= _suit_out_cards_remaining(
                rank, flush_suit, hole_cards, board_cards
            )
        total += max(0, remaining)
    return total
"""
s = s.replace(old, new)
p.write_text(s, encoding="utf-8", newline="")
print("patched src/poker/hand_eval.py")