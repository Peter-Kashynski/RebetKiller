from pathlib import Path

p = Path("src/decision/team_preflop.py")
s = p.read_text(encoding="utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
old = (
    "    peer_key = hole_cards_key(peer)\n"
    "    if _is_pocket_pair(peer_key) and peer_key not in PREMIUM_KEYS:\n"
    '        return Action(ActionKind.FOLD, f"team_both_pairs_{hero_key}")'
).replace("\n", nl)
new = (
    "    peer_key = hole_cards_key(peer)\n"
    "    if peer_key == hero_key:\n"
    '        return Action(ActionKind.FOLD, f"team_same_pair_{hero_key}")'
).replace("\n", nl)
if s.count(old) != 1:
    raise SystemExit(f"anchor {s.count(old)}x")
p.write_text(s.replace(old, new, 1), encoding="utf-8")
print("ok")