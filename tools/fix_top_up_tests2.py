from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "tests" / "test_top_up.py"


def sub(text, old, new, label, expect=1):
    n = text.count(old)
    if n != expect:
        raise SystemExit(f"{label}: expected {expect} hit(s), got {n}")
    print(f"{label}: {n} replaced")
    return text.replace(old, new)


t = T.read_text(encoding="utf-8")

t = sub(
    t,
    "TopUpConfig(buy_in_chips=25.0, threshold=0.8, min_players_at_table=4)",
    "TopUpConfig(buy_in_chips=0.0, threshold=0.8, min_players_at_table=4)",
    "learned log test",
)
t = sub(
    t,
    "TopUpRunner(TopUpConfig(buy_in_chips=100.0, threshold=0.8))",
    "TopUpRunner(TopUpConfig(buy_in_chips=0.0, threshold=0.8))",
    "survives reset test",
)
t = sub(
    t,
    "TopUpRunner(TopUpConfig(buy_in_chips=100.0, threshold=0.9))",
    "TopUpRunner(TopUpConfig(buy_in_chips=0.0, threshold=0.9))",
    "needs top up test",
)
t = sub(
    t,
    "TopUpConfig(enabled=True, buy_in_chips=25.0, threshold=0.9)",
    "TopUpConfig(enabled=True, buy_in_chips=0.0, threshold=0.9)",
    "learns 100 test",
    expect=2,
)

extra = '''


def test_config_outranks_learned_and_store():
    runner = TopUpRunner(TopUpConfig(buy_in_chips=80.0, threshold=0.9))
    runner.remember_table_buy_in(150.0)
    assert runner.table_buy_in() == 80.0
'''
if "test_config_outranks_learned_and_store" not in t:
    t = t.rstrip("\n") + extra
T.write_text(t, encoding="utf-8")
print("written")
