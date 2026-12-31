from pathlib import Path

p = Path("tests/test_aq_seat_calls.py")
s = p.read_text(encoding="utf-8")
imp = "from src.decision.action import ActionKind\n"
assert s.count(imp) == 1, f"import anchor {s.count(imp)}"
if "seat_state import SeatSnapshot" not in s:
    s = s.replace(imp, imp + "from src.state.seat_state import SeatSnapshot\n")
    p.write_text(s, encoding="utf-8", newline="")
    print("seat test: import added")
else:
    print("seat test: import already present")

q = Path("tests/test_aq_depth.py")
t = q.read_text(encoding="utf-8")

old_sig = "def _snap(hero, *, hero_stack, opp_stack=80.0, facing=True, stacks=None):\n"
assert t.count(old_sig) == 1, f"sig anchor {t.count(old_sig)}"
t = t.replace(
    old_sig,
    "def _snap(hero, *, hero_stack, opp_stack=80.0, facing=True, stacks=None,\n"
    "          folded=()):\n",
)

old_loop = '''    for anchor, post in (("1", 0.5), ("3", 1.0), ("4", 0.0)):
        seats[anchor] = SeatSnapshot(
            anchor=anchor, occupied=True, stack=stacks.get(anchor, opp_stack),
            street_bet=post,
        )
'''
assert t.count(old_loop) == 1, f"loop anchor {t.count(old_loop)}"
t = t.replace(
    old_loop,
    '''    for anchor, post in (("1", 0.5), ("3", 1.0), ("4", 0.0)):
        seats[anchor] = SeatSnapshot(
            anchor=anchor, occupied=True, stack=stacks.get(anchor, opp_stack),
            street_bet=post, folded=anchor in folded,
        )
''',
)

old_test = '''    act = decide_pairs_ak_strategy(
        _snap(["Ad", "Qc"], hero_stack=80.0, stacks={"4": 200.0})
    )
'''
assert t.count(old_test) == 1, f"test anchor {t.count(old_test)}"
t = t.replace(
    old_test,
    '''    act = decide_pairs_ak_strategy(
        _snap(["Ad", "Qc"], hero_stack=80.0, stacks={"4": 200.0}, folded=("4",))
    )
''',
)

q.write_text(t, encoding="utf-8", newline="")
print("depth test: folded flag wired")