import pathlib
p = pathlib.Path("src/decision/pairs_ak_strategy.py")
s = p.read_text(encoding="utf-8")
o = "    if snapshot.street == \"preflop\" and hero_is_big_blind_preflop(snapshot, layout):\n"
n = "    bb_cue = hero_is_big_blind_preflop(snapshot, layout) or (\n        hero_is_big_blind_preflop(snapshot, None)\n    )\n    if snapshot.street == \"preflop\" and bb_cue:\n"
print(s.count(o))
assert s.count(o) == 1
p.write_text(s.replace(o, n), encoding="utf-8", newline="\n")
print("ok")
