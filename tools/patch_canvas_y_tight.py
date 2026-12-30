import sys
from pathlib import Path

path = Path(sys.argv[1])
s = path.read_text(encoding="utf-8")

old = """  const span = Math.max(Math.abs(lo), Math.abs(hi));
  const step = Y_STEPS.find((s) => s >= span / 2) ?? 1000;
  const top = step * 2;
  return { yMin: -top, yMax: top };
"""
new = """  return { yMin: Math.floor(lo) - 1, yMax: Math.ceil(hi) + 1 };
"""
assert s.count(old) == 1, f"anchor {s.count(old)}"
path.write_text(s.replace(old, new), encoding="utf-8", newline="")
print("patched")
