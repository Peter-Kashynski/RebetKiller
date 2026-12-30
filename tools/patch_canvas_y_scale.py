import sys
from pathlib import Path

path = Path(sys.argv[1])
s = path.read_text(encoding="utf-8")

anchor = "type ClockPoint = { label: string; value: number };\n"
assert s.count(anchor) == 1, f"type anchor {s.count(anchor)}"
helper = '''
const Y_STEPS = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000];

function clockChartYAxis(values: number[]): { yMin: number; yMax: number } {
  const clean = values.filter((v) => Number.isFinite(v));
  if (clean.length === 0) return { yMin: -10, yMax: 10 };
  let lo = Math.min(0, ...clean);
  let hi = Math.max(0, ...clean);
  if (hi - lo < 10) {
    lo -= 5;
    hi += 5;
  }
  const pad = (hi - lo) * 0.08;
  lo -= pad;
  hi += pad;
  const target = (hi - lo) / 8;
  const step = Y_STEPS.find((s) => s >= target) ?? 1000;
  return {
    yMin: Math.floor(lo / step) * step,
    yMax: Math.ceil(hi / step) * step,
  };
}
'''
s = s.replace(anchor, helper + "\n" + anchor)

axis_old = "  const cumAxis = cumChartYAxis(cumValues);\n"
assert s.count(axis_old) == 1, f"axis anchor {s.count(axis_old)}"
s = s.replace(axis_old, "  const cumAxis = clockChartYAxis(cumValues);\n")

foot_old = "Y-axis steps of 100 bb."
assert s.count(foot_old) == 1, f"foot anchor {s.count(foot_old)}"
s = s.replace(foot_old, "Y-axis spans the day's low and high.")

path.write_text(s, encoding="utf-8", newline="")
print("patched")
