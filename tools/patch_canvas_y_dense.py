import sys
from pathlib import Path

path = Path(sys.argv[1])
s = path.read_text(encoding="utf-8")

old = """  let lo = Math.min(0, ...clean);
  let hi = Math.max(0, ...clean);
  if (hi - lo < 10) {
    lo -= 5;
    hi += 5;
  }
  const pad = (hi - lo) * 0.08;
  lo -= pad;
  hi += pad;
  let step = Y_STEPS.find((s) => s >= (hi - lo) / 5) ?? 1000;
  let yMin = Math.floor(lo / step) * step;
  let yMax = yMin + step * 5;
  while (yMax < hi) {
    step = Y_STEPS.find((s) => s > step) ?? step * 2;
    yMin = Math.floor(lo / step) * step;
    yMax = yMin + step * 5;
  }
  return { yMin, yMax };
}
"""
new = """  let lo = Math.min(0, ...clean);
  let hi = Math.max(0, ...clean);
  if (hi - lo < 8) {
    lo -= 4;
    hi += 4;
  }
  const range = hi - lo;
  const step = range <= 40 ? 5 : range <= 100 ? 10 : range <= 250 ? 25 : 50;
  return {
    yMin: Math.floor(lo / step) * step,
    yMax: Math.ceil(hi / step) * step,
  };
}
"""
assert s.count(old) == 1, f"anchor {s.count(old)}"
path.write_text(s.replace(old, new), encoding="utf-8", newline="")
print("patched")
