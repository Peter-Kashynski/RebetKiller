import sys
from pathlib import Path

path = Path(sys.argv[1])
s = path.read_text(encoding="utf-8")

old = """  const range = hi - lo;
  const step = range <= 40 ? 5 : range <= 100 ? 10 : range <= 250 ? 25 : 50;
  return {
    yMin: Math.floor(lo / step) * step,
    yMax: Math.ceil(hi / step) * step,
  };
"""
new = """  const span = Math.max(Math.abs(lo), Math.abs(hi));
  const step = Y_STEPS.find((s) => s >= span / 2) ?? 1000;
  const top = step * 2;
  return { yMin: -top, yMax: top };
"""
assert s.count(old) == 1, f"anchor {s.count(old)}"
path.write_text(s.replace(old, new), encoding="utf-8", newline="")
print("patched")
