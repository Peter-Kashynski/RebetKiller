from pathlib import Path

p = Path(__file__).resolve().parents[1] / "tests" / "test_top_up.py"
t = p.read_text(encoding="utf-8")

marker = "def test_seated_short_stack_learns_100_and_leaves"
i = t.index(marker)
head, tail = t[:i], t[i:]

old = "            TopUpConfig(enabled=True, buy_in_chips=0.0, threshold=0.9)\n"
new = (
    "            TopUpConfig(\n"
    "                enabled=True,\n"
    "                buy_in_chips=0.0,\n"
    "                threshold=0.9,\n"
    "                min_players_at_table=1,\n"
    "            )\n"
)
assert tail.count(old) >= 1, f"hits after marker: {tail.count(old)}"
tail = tail.replace(old, new, 1)
p.write_text(head + tail, encoding="utf-8")
print("patched the inference test only")
