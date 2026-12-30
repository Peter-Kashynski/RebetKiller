import sys
from pathlib import Path

path = Path(sys.argv[1])
s = path.read_text(encoding="utf-8")

new = """  const step = Y_STEPS.find((s) => s >= (hi - lo) / 4) ?? 1000;
  let yMin = Math.floor(lo / step) * step;
  const yMax = yMin + step * 4;
  if (yMax < hi) {
    yMin = Math.floor(lo / (step * 2)) * step * 2;
    return { yMin, yMax: yMin + step * 8 };
  }
  return { yMin, yMax };
"""
old = """  const range = hi - lo;
  const step = range <= 40 ? 5 : range <= 100 ? 10 : range <= 250 ? 25 : 50;
  return {
    yMin: Math.floor(lo / step) * step,
    yMax: Math.ceil(hi / step) * step,
  };
"""
assert s.count(new) == 1, f"anchor {s.count(new)}"
path.write_text(s.replace(new, old), encoding="utf-8", newline="")
print("reverted")
