import re
from pathlib import Path

p = Path(__file__).resolve().parents[1] / "tests" / "test_top_up.py"
t = p.read_text(encoding="utf-8")

marker = "def test_seated_short_stack_learns_100_and_leaves"
i = t.index(marker)
head, tail = t[:i], t[i:]

pattern = re.compile(r"TopUpConfig\(enabled=True, buy_in_chips=0\.0, threshold=0\.9\)")
tail2, n = pattern.subn(
    "TopUpConfig(enabled=True, buy_in_chips=0.0, threshold=0.9, min_players_at_table=1)",
    tail,
    count=1,
)
print("regex hits after marker:", n)
if n == 0:
    print(repr(tail[:300]))
else:
    p.write_text(head + tail2, encoding="utf-8")
    print("patched")
