import pathlib
p = pathlib.Path("src/decision/pairs_ak_strategy.py")
s = p.read_text(encoding="utf-8")
o = "    layout = _load_table_layout(snapshot)\n    if not hero_is_big_blind_preflop(snapshot, layout):\n        return False\n"
n = "    layout = _load_table_layout(snapshot)\n    if not (\n        hero_is_big_blind_preflop(snapshot, layout)\n        or hero_is_big_blind_preflop(snapshot, None)\n    ):\n        return False\n"
print(s.count(o))
assert s.count(o) == 1
p.write_text(s.replace(o, n), encoding="utf-8", newline="\n")
print("ok")
