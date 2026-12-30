"""Sample the daily chart in time order instead of last-write-wins."""

from pathlib import Path

p = Path("tools/dashboard.py")
s = p.read_text(encoding="utf-8")

old = '''    by_minute = {}
    for stamp, value in zip(times, values):
        m = minutes(stamp)
        if m is not None:
            by_minute[m] = value
'''
assert s.count(old) == 1, f"anchor {s.count(old)}"
new = '''    by_minute = {}
    pairs = [(minutes(stamp), value) for stamp, value in zip(times, values)]
    for minute, value in sorted(
        (pair for pair in pairs if pair[0] is not None), key=lambda pair: pair[0]
    ):
        by_minute[minute] = value
'''
s = s.replace(old, new)

p.write_text(s, encoding="utf-8", newline="")
print("patched tools/dashboard.py")