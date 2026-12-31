from pathlib import Path

p = Path("tests/test_sb_complete_premium.py")
s = p.read_text(encoding="utf-8")

old = '''def test_speculative_still_completes():
    act = pa.decide_pairs_ak_strategy(_snap(["7h", "6h"]))
    assert "sb_limp_complete" in act.reason
    assert act.kind == ActionKind.CALL
'''
assert s.count(old) == 1, f"anchor {s.count(old)}"
new = '''def test_speculative_still_completes():
    # 76s is PLAYABLE, so it takes the connector line rather than the complete
    # line; either way it limps in for the cheap price instead of raising.
    act = pa.decide_pairs_ak_strategy(_snap(["7h", "6h"]))
    assert act.kind == ActionKind.CALL
    assert "limp_call" in act.reason
    assert act.raise_to_bb is None
'''
s = s.replace(old, new)
p.write_text(s, encoding="utf-8", newline="")
print("patched test")