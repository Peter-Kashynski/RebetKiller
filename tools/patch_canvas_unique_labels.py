import sys
from pathlib import Path

path = Path(sys.argv[1])
s = path.read_text(encoding="utf-8")

old = """    const onTick =
      minute % labelStep === 0 || minute === start || minute === end;
    out.push({
      label: onTick
        ? `${String(Math.floor(minute / 60)).padStart(2, "0")}:${String(
            minute % 60,
          ).padStart(2, "0")}`
        : "",
      value: last,
    });
"""
new = """    out.push({
      label: `${String(Math.floor(minute / 60)).padStart(2, "0")}:${String(
        minute % 60,
      ).padStart(2, "0")}`,
      value: last,
    });
"""
assert s.count(old) == 1, f"anchor {s.count(old)}"
path.write_text(s.replace(old, new), encoding="utf-8", newline="")
print("patched")
