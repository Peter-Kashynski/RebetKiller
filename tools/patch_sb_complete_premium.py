"""Premiums must not take the SB cheap-complete line."""

from pathlib import Path

p = Path("src/decision/pairs_ak_strategy.py")
s = p.read_text(encoding="utf-8")

old_sb = '''def _decide_sb_limped_cheap_complete(snapshot: HandSnapshot) -> Action | None:
    if not _sb_limped_half_bb_complete_spot(snapshot):
        return None
    key = hole_cards_key(snapshot.hero_hole_cards)
    if not sb_limped_complete_call_shape(key):
        return None
'''
assert s.count(old_sb) == 1, f"sb anchor {s.count(old_sb)}"
new_sb = '''def _decide_sb_limped_cheap_complete(snapshot: HandSnapshot) -> Action | None:
    if not _sb_limped_half_bb_complete_spot(snapshot):
        return None
    key = hole_cards_key(snapshot.hero_hole_cards)
    # Playable hands keep their own lines; QQ+/AK open rather than complete.
    if key in PLAYABLE or key in PREMIUM_PAIRS or key in AK_HANDS:
        return None
    if not sb_limped_complete_call_shape(key):
        return None
'''
s = s.replace(old_sb, new_sb)

old_btn = '''    key = hole_cards_key(snapshot.hero_hole_cards)
    if key in PLAYABLE:
        return None
'''
assert s.count(old_btn) == 1, f"btn anchor {s.count(old_btn)}"
s = s.replace(
    old_btn,
    '''    key = hole_cards_key(snapshot.hero_hole_cards)
    if key in PLAYABLE or key in PREMIUM_PAIRS or key in AK_HANDS:
        return None
''',
)

p.write_text(s, encoding="utf-8", newline="")
print("patched src/decision/pairs_ak_strategy.py")