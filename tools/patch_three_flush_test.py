import pathlib
p = pathlib.Path("tests/test_pairs_ak_strategy.py")
s = p.read_text(encoding="utf-8")
pairs = [
    ("def test_set_three_flush_calls_half_to_pot_and_folds_over_pot():", "def test_set_three_flush_calls_half_to_75_and_folds_over_75():"),
    ("set_straight_3flush_call_half_to_pot", "set_straight_3flush_call_half_to_75pot"),
    ("set_straight_3flush_fold_over_pot", "set_straight_3flush_fold_over_75pot"),
]
for o, n in pairs:
    print(o, s.count(o))
    assert s.count(o) == 1
    s = s.replace(o, n)
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
