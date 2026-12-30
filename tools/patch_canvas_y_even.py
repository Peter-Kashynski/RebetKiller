import sys
from pathlib import Path

path = Path(sys.argv[1])
s = path.read_text(encoding="utf-8")

old = """  const target = (hi - lo) / 8;
  const step = Y_STEPS.find((s) => s >= target) ?? 1000;
  return {
    yMin: Math.floor(lo / step) * step,
    yMax: Math.ceil(hi / step) * step,
  };
}
"""
new = """  let step = Y_STEPS.find((s) => s >= (hi - lo) / 5) ?? 1000;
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
assert s.count(old) == 1, f"anchor {s.count(old)}"
path.write_text(s.replace(old, new), encoding="utf-8", newline="")
print("patched")
