import sys
from pathlib import Path

path = Path(sys.argv[1])
s = path.read_text(encoding="utf-8")

old = """  const cumClock = buildClockSeries(
    cumValues,
    dayRow?.times,
    dayRow?.time_start,
    dayRow?.time_end,
  );
"""
assert s.count(old) == 1, f"anchor {s.count(old)}"
new = """  const cumDay =
    (data.daily ?? []).find(
      (d) =>
        d.date === selectedDay ||
        (selectedDay.length >= 10 && d.date.slice(5) === selectedDay.slice(5)),
    ) ?? null;
  const cumClock = buildClockSeries(
    cumValues,
    cumDay?.times,
    cumDay?.time_start,
    cumDay?.time_end,
  );
"""
path.write_text(s.replace(old, new), encoding="utf-8", newline="")
print("patched")
