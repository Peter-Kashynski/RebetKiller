from pathlib import Path

p = Path("src/stats/strategy_pnl.py")
s = p.read_text(encoding="utf-8")

field_anchor = "    _hand_pnl_seq: int = 0\n"
assert s.count(field_anchor) == 1, f"field anchor {s.count(field_anchor)}"
s = s.replace(
    field_anchor,
    field_anchor + "    _seen_hands: set[tuple] = field(default_factory=set)\n",
)

skip_anchor = """    if _skip_day_restart_hand(rec, day_restart):
        return found_default

    report.hand_pnl_rows += 1
"""
new_skip = """    if _skip_day_restart_hand(rec, day_restart):
        return found_default

    # Both team accounts log the shared table; the same hand has the same
    # timestamp and pot in each log. Count it once.
    seen_key = (rec.get("ts"), rec.get("hand_max_pot"))
    if seen_key[0]:
        if seen_key in report._seen_hands:
            return found_default
        report._seen_hands.add(seen_key)

    report.hand_pnl_rows += 1
"""
assert s.count(skip_anchor) == 1, f"skip anchor {s.count(skip_anchor)}"
s = s.replace(skip_anchor, new_skip)
p.write_text(s, encoding="utf-8", newline="")
print("patched")
