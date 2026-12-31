import json
from collections import Counter
from pathlib import Path

runs = Path("runs")
files = sorted(runs.glob("*.jsonl"))
print(f"jsonl files: {len(files)}")
for p in files:
    print(f"  {p.name}  {p.stat().st_size / 1e6:.2f} MB")

names = ["bobbymack", "johnbowerisanit", "vishy", "robjungle2"]
print("\nfilename matches:")
for n in names:
    hits = [p.name for p in files if n in p.name.lower()]
    print(f"  {n}: {hits or 'none'}")

sources = Counter()
keys = Counter()
for p in files:
    with p.open(encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            if '"hand_pnl"' not in line:
                continue
            try:
                rec = json.loads(line)
            except Exception:
                continue
            if rec.get("event") != "hand_pnl":
                continue
            sources[str(rec.get("source"))] += 1
            keys.update(rec.keys())

print("\nsource values:", sources.most_common(15))
print("\nsample record keys:", [k for k, _ in keys.most_common(40)])
