from pathlib import Path

p = Path("src/decision/team_preflop.py")
s = p.read_text(encoding="utf-8")
old = "card = _rank_char(rank) + suit"
new = "card = (_rank_char(rank) + suit).lower()"
n = s.count(old)
if n != 2:
    raise SystemExit(f"expected 2, found {n}")
p.write_text(s.replace(old, new), encoding="utf-8")
print("ok", n)