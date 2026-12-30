"""List suspicious hand_pnl rows (large swings, buy-in hints)."""

from __future__ import annotations

import glob
import json
from pathlib import Path

MIN = 8.0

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
            chips = rec.get("profit_chips") or 0.0
            if abs(chips) < MIN:
                continue
            rows.append(
                (
                    rec.get("ts", "")[11:19],
                    Path(name).name,
                    round(chips, 2),
                    rec.get("buy_in_excluded_chips"),
                    rec.get("hero_stack_start"),
                    rec.get("hero_stack_end"),
                    rec.get("hand_max_pot"),
                    rec.get("hero_saw_flop"),
                )
            )

rows.sort()
print(f"{len(rows)} rows over {MIN} chips\n")
print("time     file                        chips  excl  start  end   pot  flop")
for r in rows[:40]:
    print(f"{r[0]}  {r[1]:<26} {r[2]:>7} {str(r[3]):>5} {str(r[4]):>6} {str(r[5]):>6} {str(r[6]):>5} {r[7]}")
