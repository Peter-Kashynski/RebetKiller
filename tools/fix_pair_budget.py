from pathlib import Path

p = Path(__file__).resolve().parents[1] / "src" / "decision" / "team_preflop.py"
t = p.read_text(encoding="utf-8")
old = "        budget = _WAIT_PEER_S_PAIR if _is_pocket_pair(key[1]) else _WAIT_PEER_S_TRASH\n"
new = (
    "        budget = (\n"
    "            _WAIT_PEER_S_PAIR\n"
    "            if _is_pocket_pair(hole_cards_key(snapshot.hero_hole_cards) or \"\")\n"
    "            else _WAIT_PEER_S_TRASH\n"
    "        )\n"
)
assert t.count(old) == 1, f"hits: {t.count(old)}"
p.write_text(t.replace(old, new), encoding="utf-8")
print("pair budget reads the hole cards again")
