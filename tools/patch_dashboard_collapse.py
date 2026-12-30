from pathlib import Path

p = Path("tools/dashboard.py")
s = p.read_text(encoding="utf-8")
old = """    points = []
    for minute, value in zip(times, values):
        m = minutes(minute)
        if m is None or m < start or m > end:
            continue
        points.append(f"{x_for(m):.1f},{y_for(value):.1f}")
"""
new = """    by_minute = {}
    for stamp, value in zip(times, values):
        m = minutes(stamp)
        if m is not None:
            by_minute[m] = value
    points = []
    last = values[0]
    for minute in range(start, end + 3):
        if minute in by_minute:
            last = by_minute[minute]
        points.append(f"{x_for(minute):.1f},{y_for(last):.1f}")
"""
assert s.count(old) == 1, f"anchor {s.count(old)}"
p.write_text(s.replace(old, new), encoding="utf-8", newline="")
print("patched")
