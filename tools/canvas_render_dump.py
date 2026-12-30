import sys
from pathlib import Path

path = Path(sys.argv[1])
text = path.read_text(encoding="utf-8")

if "time_start?" not in text:
    anchor = "type DailyRow = {\n  date: string;\n"
    if text.count(anchor) != 1:
        print(f"ABORT: DailyRow anchor count {text.count(anchor)}")
        raise SystemExit(1)
    text = text.replace(
        anchor,
        anchor
        + "  times?: (string | null)[];\n"
        + "  time_start?: string | null;\n"
        + "  time_end?: string | null;\n",
    )
    path.write_text(text, encoding="utf-8", newline="")
    print("types added")
else:
    print("types already present")

lines = text.splitlines()
start = 0
for i, line in enumerate(lines):
    if "GENERATED_PNL_DATA_END" in line:
        start = i + 1
print(f"--- render region from line {start + 1} of {len(lines)} ---")
for i in range(start, min(len(lines), start + 320)):
    print(f"{i + 1:>5} {lines[i]}")
