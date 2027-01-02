import json
from pathlib import Path

p = Path("runs/strategy_pnl_dashboard.json")
t = p.read_text(encoding="utf-8")
print("today appears in file:", "2027-01-01" in t, "| count:", t.count("2027-01-01"))
print("tomorrow appears in file:", "2027-01-02" in t, "| count:", t.count("2027-01-02"))

d = json.loads(t)
print("top keys:", list(d.keys()))
for k, v in d.items():
    if isinstance(v, dict):
        print(f"  {k}: dict, keys {list(v.keys())[-8:]}")
    elif isinstance(v, list):
        print(f"  {k}: list, len {len(v)}")
    else:
        print(f"  {k}: {v!r}")
