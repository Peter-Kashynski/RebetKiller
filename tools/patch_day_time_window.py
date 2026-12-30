from pathlib import Path

p = Path("src/stats/strategy_pnl.py")
s = p.read_text(encoding="utf-8")

helper_anchor = "def _touch_day(report: PnlReport, day: str) -> DayPnlSummary:\n"
assert s.count(helper_anchor) == 1, f"helper anchor {s.count(helper_anchor)}"
helper = '''def _day_time_window(
    times: list[str | None], date_iso: str
) -> tuple[str | None, str | None]:
    """Axis span: first logged hour -> now (today) or last hand (past days)."""
    stamps = [t for t in times if t]
    if not stamps:
        return None, None
    start = stamps[0].split(":")[0].zfill(2) + ":00"
    now = datetime.now(PNL_DAILY_TIMEZONE)
    if date_iso == now.date().isoformat():
        end = now.strftime("%H:%M")
    else:
        end = stamps[-1]
    if end < start:
        end = start
    return start, end


'''
s = s.replace(helper_anchor, helper + helper_anchor)

out_old = '                    "times": d.times,\n'
out_new = out_old + '''                    "time_start": _day_time_window(d.times, d.date)[0],
                    "time_end": _day_time_window(d.times, d.date)[1],
'''
assert s.count(out_old) == 1, f"output anchor {s.count(out_old)}"
s = s.replace(out_old, out_new)
p.write_text(s, encoding="utf-8", newline="")
print("patched")
