import sys
from pathlib import Path

path = Path(sys.argv[1])
s = path.read_text(encoding="utf-8")

old = """  const span = end - start;
  const labelStep = span < 360 ? 30 : 60;
  const out: ClockPoint[] = [];
  let last = values[0] ?? 0;
  for (let minute = start; minute <= end; minute += 1) {
    const hit = byMinute.get(minute);
    if (hit !== undefined) last = hit;
    if (minute % labelStep !== 0 && minute !== start && minute !== end) continue;
    out.push({
      label: `${String(Math.floor(minute / 60)).padStart(2, "0")}:${String(
        minute % 60,
      ).padStart(2, "0")}`,
      value: last,
    });
  }
  if (out.length > 1) {
    out.push({ label: "", value: last });
  }
  return out;
"""
new = """  const span = end - start;
  const labelStep = span < 360 ? 30 : 60;
  const out: ClockPoint[] = [];
  let last = values[0] ?? 0;
  const stop = end + 2;
  for (let minute = start; minute <= stop; minute += 1) {
    const hit = byMinute.get(minute);
    if (hit !== undefined) last = hit;
    const onTick =
      minute % labelStep === 0 || minute === start || minute === end;
    out.push({
      label: onTick
        ? `${String(Math.floor(minute / 60)).padStart(2, "0")}:${String(
            minute % 60,
          ).padStart(2, "0")}`
        : "",
      value: last,
    });
  }
  return out;
"""
assert s.count(old) == 1, f"anchor {s.count(old)}"
path.write_text(s.replace(old, new), encoding="utf-8", newline="")
print("patched")
