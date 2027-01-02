from pathlib import Path

p = Path(__file__).resolve().parents[1] / "tests" / "test_team_peer_timeout.py"
t = p.read_text(encoding="utf-8")
old = '    clock["t"] += 2.0\n'
new = '    clock["t"] += tp._WAIT_PEER_S_PAIR + 0.05\n'
assert t.count(old) == 1, f"hits: {t.count(old)}"
p.write_text(t.replace(old, new), encoding="utf-8")
print("pair test now advances past the pair budget")
