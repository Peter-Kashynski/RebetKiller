"""Restore the canvas and show the region that failed to compile."""
from __future__ import annotations

import shutil
from pathlib import Path

CANVAS = (
    Path.home()
    / ".cursor"
    / "projects"
    / "c-Users-glitter8831-OneDrive-Desktop-Projects-RebetKiller"
    / "canvases"
    / "strategy-profitability.canvas.tsx"
)
bak = CANVAS.with_suffix(".bak")
if bak.is_file():
    shutil.copy2(bak, CANVAS)
    print(f"restored from {bak.name}")
else:
    print("no .bak to restore")

text = CANVAS.read_text(encoding="utf-8")
print(f"has open-browser: {'open-browser' in text}")
lines = text.splitlines()
print(f"lines: {len(lines)}")

for lo, hi in ((17835, 17870),):
    print(f"\n--- lines {lo}-{hi} ---")
    for i in range(lo - 1, min(len(lines), hi)):
        print(f"{i + 1:>6} {lines[i]}")
