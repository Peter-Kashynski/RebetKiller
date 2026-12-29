import pathlib
p = pathlib.Path("src/poker/position_8max.py")
s = p.read_text(encoding="utf-8")
o = "    if (\n        max_live_villain > hb + 0.03\n        and live_at_double >= 2\n        and live_at_max == live_at_double\n    ):\n"
n = "    if (\n        max_live_villain > hb + 0.03\n        and live_at_double >= 2\n        and live_at_max == live_at_double\n        and hb >= 0.45\n    ):\n"
print(s.count(o))
assert s.count(o) == 1
p.write_text(s.replace(o, n), encoding="utf-8", newline="\n")

p = pathlib.Path("src/decision/pairs_ak_strategy.py")
s = p.read_text(encoding="utf-8")
edits = []
edits.append((
 "    hero_is_big_blind_preflop,\n",
 "    hero_is_big_blind_preflop,\n    _hero_unacted_bb_from_posts,\n",
))
edits.append((
 "    bb_cue = hero_is_big_blind_preflop(snapshot, layout) or (\n        hero_is_big_blind_preflop(snapshot, None)\n    )\n",
 "    bb_cue = _hero_unacted_bb_from_posts(snapshot) or hero_is_big_blind_preflop(\n        snapshot, layout\n    )\n",
))
edits.append((
 "    bb_size = _preflop_bb_size(snapshot)\n    if bb_size is None or bb_size < 0.01:\n        return False\n    if voluntary_raise_present(snapshot, bb_size=bb_size):\n",
 "    bb_size = infer_bb_size(snapshot)\n    if bb_size is None or bb_size < 0.01:\n        return False\n    if _hero_unacted_bb_from_posts(snapshot):\n        return False\n    if voluntary_raise_present(snapshot, bb_size=bb_size):\n",
))
edits.append((
 "    if not (\n        hero_is_big_blind_preflop(snapshot, layout)\n        or hero_is_big_blind_preflop(snapshot, None)\n    ):\n        return False\n",
 "    if not _hero_unacted_bb_from_posts(snapshot) and not hero_is_big_blind_preflop(\n        snapshot, layout\n    ):\n        return False\n",
))
for o2, n2 in edits:
    c = s.count(o2)
    print("count", c)
    if c != 1:
        raise SystemExit("anchor count %d for %r" % (c, o2[:50]))
    s = s.replace(o2, n2)
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
