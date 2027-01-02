from pathlib import Path

p = Path(__file__).resolve().parents[1] / "src" / "decision" / "pairs_ak_strategy.py"
t = p.read_text(encoding="utf-8")

if "def _flush_possible_on_board" in t:
    print("helper already defined")
else:
    helper = (
        "def _flush_possible_on_board(board: list[str]) -> bool:\n"
        "    \"\"\"True when three or more of one suit are on the board.\"\"\"\n"
        "    suits = [c.strip()[-1:].lower() for c in board if c and len(c.strip()) >= 2]\n"
        "    return any(suits.count(s) >= 3 for s in set(suits))\n"
        "\n"
        "\n"
    )
    anchor = "def _hero_nut_flush("
    assert t.count(anchor) == 1, f"anchor hits: {t.count(anchor)}"
    t = t.replace(anchor, helper + anchor, 1)
    p.write_text(t, encoding="utf-8")
    print("helper added")
