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
new = """  const step = Y_STEPS.find((s) => s >= (hi - lo) / 4) ?? 1000;
  let yMin = Math.floor(lo / step) * step;
  const yMax = yMin + step * 4;
  if (yMax < hi) {
    yMin = Math.floor(lo / (step * 2)) * step * 2;
    return { yMin, yMax: yMin + step * 8 };
  }
  return { yMin, yMax };
"""
assert s.count(old) == 1, f"anchor {s.count(old)}"
path.write_text(s.replace(old, new), encoding="utf-8", newline="")
print("patched")
