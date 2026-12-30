"""Find consecutive hand_pnl rows that reverse each other (top-up signature)."""

from __future__ import annotations

import glob
import json
from pathlib import Path

rows = []
for pattern in ("runs/team_*.jsonl", "runs/dom_watch*.jsonl"):
    for name in glob.glob(pattern):
        for line in Path(name).read_text(encoding="utf-8", errors="replace").splitlines():
            if '"hand_pnl"' not in line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not (rec.get("ts") or "").startswith("2026-12-30"):
                continue
            rows.append(
                (
                    rec.get("ts", "")[11:19],
                    float(rec.get("profit_chips") or 0.0),
                    rec.get("buy_in_excluded_chips"),
                    rec.get("hero_stack_start"),
                    rec.get("hero_stack_end"),
                    rec.get("hero_saw_flop"),
                )
            )
rows.sort()

hits = 0
for prev, cur in zip(rows, rows[1:]):
    a, b = prev[1], cur[1]
    if a == 0 or b == 0 or (a > 0) == (b > 0):
        continue
    if abs(abs(a) - abs(b)) > max(3.0, abs(a) * 0.2):
        continue
    hits += 1
    print(
        f"{prev[0]} {a:+7.2f} (excl {prev[2]}, {prev[3]}->{prev[4]}, flop {prev[5]})"
        f"  ||  {cur[0]} {b:+7.2f} (excl {cur[2]}, {cur[3]}->{cur[4]}, flop {cur[5]})"
    )
print(f"\n{hits} reversal pairs")
