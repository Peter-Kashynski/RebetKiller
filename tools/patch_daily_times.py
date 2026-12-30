from pathlib import Path

p = Path("src/stats/strategy_pnl.py")
s = p.read_text(encoding="utf-8")

cls_old = '''@dataclass
class DayPnlSummary:
    date: str
    hands: int = 0
    flop_hands: int = 0
    profit_chips: float = 0.0
    profit_bb: float = 0.0
    wins: int = 0
    losses: int = 0
    breakeven: int = 0
    cumulative_bb: list[float] = field(default_factory=list)
'''
cls_new = '''@dataclass
class DayPnlSummary:
    date: str
    hands: int = 0
    flop_hands: int = 0
    profit_chips: float = 0.0
    profit_bb: float = 0.0
    wins: int = 0
    losses: int = 0
    breakeven: int = 0
    cumulative_bb: list[float] = field(default_factory=list)
    # Local time-of-day ("HH:MM") per hand, aligned with cumulative_bb.
    times: list[str | None] = field(default_factory=list)
'''
assert s.count(cls_old) == 1, f"class anchor {s.count(cls_old)}"
s = s.replace(cls_old, cls_new)

merge_old = '''            cur.cumulative_bb.extend(base + x for x in row.cumulative_bb)
'''
merge_new = merge_old + "            cur.times.extend(row.times)\n"
assert s.count(merge_old) == 1, f"merge anchor {s.count(merge_old)}"
s = s.replace(merge_old, merge_new)

append_old = "    day.cumulative_bb.append(day_prev + profit_bb)\n"
append_new = append_old + '''    day_ts = _parse_record_ts(rec)
    day.times.append(
        day_ts.astimezone(PNL_DAILY_TIMEZONE).strftime("%H:%M")
        if day_ts is not None
        else None
    )
'''
assert s.count(append_old) == 1, f"append anchor {s.count(append_old)}"
s = s.replace(append_old, append_new)

out_old = '                    "cumulative_bb": [round(x, 4) for x in d.cumulative_bb],\n'
out_new = out_old + '                    "times": d.times,\n'
assert s.count(out_old) == 1, f"output anchor {s.count(out_old)}"
s = s.replace(out_old, out_new)
p.write_text(s, encoding="utf-8", newline="")
print("patched")
