import pathlib
p = pathlib.Path("tests/test_aa_reraise.py")
s = p.read_text(encoding="utf-8")
o = "team_premium_3bet_50"
n = "team_premium_3bet_3bet_50"
print(s.count(o))
assert s.count(o) == 1
p.write_text(s.replace(o, n), encoding="utf-8", newline="\n")
print("ok")
