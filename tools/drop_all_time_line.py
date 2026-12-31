"""Remove the all-time summary line from the browser dashboard."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

DASH = Path("tools/dashboard.py")
CANVAS = (
    Path.home()
    / ".cursor/projects/c-Users-glitter8831-OneDrive-Desktop-Projects-RebetKiller"
    / "canvases/strategy-profitability.canvas.tsx"
)
if not CANVAS.exists():
    hits = list((Path.home() / ".cursor/projects").glob(
        "*/canvases/strategy-profitability.canvas.tsx"))
    CANVAS = hits[0] if hits else None

src = DASH.read_text(encoding="utf-8")
if 'class="stats">all-time' in src:
    shutil.copy2(DASH, DASH.with_suffix(".py.bak"))
    lines = src.splitlines(keepends=True)
    start = next(i for i, line in enumerate(lines) if 'class="stats">all-time' in line)
    end = start
    while "</p>" not in lines[end]:
        end += 1
    removed = "".join(lines[start : end + 1])
    del lines[start : end + 1]
    DASH.write_text("".join(lines), encoding="utf-8")
    try:
        py_compile.compile(str(DASH), doraise=True)
    except py_compile.PyCompileError as exc:
        shutil.copy2(DASH.with_suffix(".py.bak"), DASH)
        raise SystemExit(f"compile failed, reverted:\n{exc}")
    print("browser page: removed")
    for row in removed.rstrip().splitlines():
        print(f"   {row.strip()}")
else:
    print("browser page: all-time line not found")

if CANVAS is None:
    print("\ncanvas: not found")
else:
    raw = CANVAS.read_text(encoding="utf-8")
    clines = raw.splitlines()
    idxs = [i for i, line in enumerate(clines) if "all-time" in line]
    print(f"\ncanvas: {len(idxs)} match(es) in {CANVAS.name}")
    closers = ("</Text>", "</span>", "</div>", "</>", "</p>")
    for i in idxs:
        lo, hi = max(0, i - 6), min(len(clines), i + 7)
        print(f"--- lines {lo + 1}-{hi} ---")
        for n in range(lo, hi):
            mark = ">>" if n == i else "  "
            print(f"{n + 1:>6}{mark} {clines[n]}")

    if len(idxs) == 1 and any(c in clines[idxs[0]] for c in closers):
        shutil.copy2(CANVAS, CANVAS.with_suffix(".tsx.bak"))
        drop = idxs[0]
        print(f"\ncanvas: single-line element, deleting line {drop + 1}")
        del clines[drop]
        CANVAS.write_text("\n".join(clines) + "\n", encoding="utf-8")
    elif idxs:
        print("\ncanvas: multi-line element left alone, paste the dump")

print("\nrebuilding ...")
proc = subprocess.run([sys.executable, str(DASH)], capture_output=True, text=True)
print(proc.stdout.strip())
if proc.returncode:
    print(proc.stderr[-1500:])
    raise SystemExit(proc.returncode)

out = Path("runs/dashboard.html")
html = out.read_text(encoding="utf-8")
print(f"all-time still in page: {'all-time' in html}")
print(f"day links kept: {html.count(chr(60) + 'a href=\"#')}")
