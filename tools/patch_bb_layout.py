import pathlib
p = pathlib.Path("src/decision/pairs_ak_strategy.py")
s = p.read_text(encoding="utf-8")
edits = []
edits.append((
 "    bb_cue = _hero_unacted_bb_from_posts(snapshot) or hero_is_big_blind_preflop(\n        snapshot, layout\n    )\n",
 "    bb_cue = hero_is_big_blind_preflop(snapshot, layout)\n",
))
edits.append((
 "    if not _hero_unacted_bb_from_posts(snapshot) and not hero_is_big_blind_preflop(\n        snapshot, layout\n    ):\n        return False\n",
 "    if not hero_is_big_blind_preflop(snapshot, layout):\n        return False\n",
))
edits.append((
 "    bb_size = infer_bb_size(snapshot)\n    if bb_size is None or bb_size < 0.01:\n        return False\n    if _hero_unacted_bb_from_posts(snapshot):\n        return False\n    if voluntary_raise_present(snapshot, bb_size=bb_size):\n",
 "    bb_size = infer_bb_size(snapshot)\n    if bb_size is None or bb_size < 0.01:\n        return False\n    if voluntary_raise_present(snapshot, bb_size=bb_size):\n",
))
for o, n in edits:
    c = s.count(o)
    print("count", c)
    if c != 1:
        raise SystemExit("anchor count %d for %r" % (c, o[:50]))
    s = s.replace(o, n)
p.write_text(s, encoding="utf-8", newline="\n")

p = pathlib.Path("tests/test_bb_min_open.py")
s = p.read_text(encoding="utf-8")
blk = "    monkeypatch.setattr(\n        \"src.decision.pairs_ak_strategy._load_table_layout\",\n        lambda _snap: TableLayout8(button_anchor=2),\n    )\n"
pairs = [
    ("def test_bb_min_open_sb_folded_callers_still_call_one_gapper():", "def test_bb_min_open_sb_folded_callers_still_call_one_gapper(monkeypatch):"),
    ("def test_bb_min_open_sb_folded_ak_3bets_and_aq_calls():", "def test_bb_min_open_sb_folded_ak_3bets_and_aq_calls(monkeypatch):"),
]
for o, n in pairs:
    c = s.count(o)
    print("count", c)
    if c != 1:
        raise SystemExit("def count %d" % c)
    s = s.replace(o, n + "\n" + blk)
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
