from pathlib import Path

p = Path("src/main.py")
s = p.read_text(encoding="utf-8")
old = "not snap.hero_folded"
assert s.count(old) == 1, f"anchor count {s.count(old)}"
s = s.replace(old, old + " and len(snap.hero_hole_cards) >= 2")
p.write_text(s, encoding="utf-8", newline="")
print("patched")
