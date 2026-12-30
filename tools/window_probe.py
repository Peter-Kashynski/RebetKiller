"""Dump hand_pnl rows in a time window with stack continuity."""

from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

lo, hi = sys.argv[1], sys.argv[2]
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
            stamp = (rec.get("ts") or "")[11:19]
            if not stamp or not (lo <= stamp <= hi):
                continue
            rows.append(
                (
                    stamp,
                    Path(name).name.replace("team_", "").replace(".jsonl", ""),
                    float(rec.get("profit_chips") or 0.0),
                    rec.get("buy_in_excluded_chips"),
                    rec.get("hero_stack_start"),
                    rec.get("hero_stack_end"),
                    rec.get("hand_max_pot"),
                    rec.get("hero_saw_flop"),
                )
            )
rows.sort()
print("time      acct            chips  excl   start    end    pot flop  chain")
prev_end = None
for r in rows:
    chain = "" if prev_end is None else ("ok" if abs(prev_end - (r[4] or 0)) < 0.02 else f"GAP {prev_end}->{r[4]}")
    print(f"{r[0]}  {r[1]:<12} {r[2]:>7.2f} {str(r[3]):>5} {str(r[4]):>7} {str(r[5]):>6} {str(r[6]):>6} {str(r[7]):>5}  {chain}")
    prev_end = r[5]
print(f"\n{len(rows)} rows")
