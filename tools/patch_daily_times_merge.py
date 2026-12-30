from pathlib import Path

p = Path("src/stats/strategy_pnl.py")
s = p.read_text(encoding="utf-8")
old = """                    cumulative_bb=list(row.cumulative_bb),
                )
                continue
"""
new = """                    cumulative_bb=list(row.cumulative_bb),
                    times=list(row.times),
                )
                continue
"""
assert s.count(old) == 1, f"anchor {s.count(old)}"
p.write_text(s.replace(old, new), encoding="utf-8", newline="")
print("patched")
