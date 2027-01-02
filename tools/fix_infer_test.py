from pathlib import Path

p = Path(__file__).resolve().parents[1] / "tests" / "test_top_up.py"
t = p.read_text(encoding="utf-8")
old = (
    "        runner = TopUpRunner(\n"
    "            TopUpConfig(enabled=True, buy_in_chips=0.0, threshold=0.9)\n"
    "        )\n"
    "        reader = MagicMock()\n"
)
new = (
    "        runner = TopUpRunner(\n"
    "            TopUpConfig(\n"
    "                enabled=True,\n"
    "                buy_in_chips=0.0,\n"
    "                threshold=0.9,\n"
    "                min_players_at_table=1,\n"
    "            )\n"
    "        )\n"
    "        reader = MagicMock()\n"
)
assert t.count(old) == 1, f"hits: {t.count(old)}"
p.write_text(t.replace(old, new), encoding="utf-8")
print("inference test now passes the disabled-runner guard")
