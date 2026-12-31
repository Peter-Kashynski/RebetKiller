"""The BB-defend gutter test predates the flush-out filter; its board was two-tone."""

from pathlib import Path

p = Path("tests/test_pairs_ak_strategy.py")
s = p.read_text(encoding="utf-8")

marker = "def test_bb_defend_vs_open_gutshot_uses_spec_line():\n"
assert s.count(marker) == 1, f"def anchor {s.count(marker)}"
head, sep, tail = s.partition(marker)

old = '        board_cards=["Js", "8h", "2h"],\n'
assert old in tail, "board line missing after the def"
new = (
    "        # 2c, not 2h: a two-tone board makes the Th a flush card and the\n"
    "        # gutter 3 clean outs, which is below the price for this pot.\n"
    '        board_cards=["Js", "8h", "2c"],\n'
)
tail = tail.replace(old, new, 1)

p.write_text(head + sep + tail, encoding="utf-8", newline="")
print("patched gutter test board")