"""Make the canvas browser button compact instead of full width."""
from __future__ import annotations

import re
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

with open(CANVAS, encoding="utf-8", newline="") as fh:
    lines = fh.read().splitlines(keepends=True)

hit = next((i for i, l in enumerate(lines) if "Open in browser" in l), None)
print(f"button line: {hit + 1 if hit is not None else None}")
if hit is None:
    raise SystemExit("button not found")

url = re.search(r'window\.open\("([^"]+)"', lines[hit])
if not url:
    raise SystemExit("url not found in the button line")

indent = lines[hit][: len(lines[hit]) - len(lines[hit].lstrip())]
lines[hit] = (
    f'{indent}<Button variant="secondary" '
    'style={{ alignSelf: "flex-start", width: "fit-content", '
    'padding: "3px 9px", borderRadius: 6, fontSize: 11, lineHeight: 1.4, '
    'background: "#2f6feb", color: "#ffffff", '
    'border: "1px solid #6ea0ff", fontWeight: 800 }} '
    f'onClick={{() => window.open("{url.group(1)}", "_blank")}}>'
    "\u2197 Open in browser</Button>\n"
)

shutil.copy2(CANVAS, CANVAS.with_suffix(".bak9"))
with open(CANVAS, "w", encoding="utf-8", newline="") as fh:
    fh.write("".join(lines))

print(f"  ok  restyled at line {hit + 1}")
print(f"  backup: {CANVAS.with_suffix('.bak9')}")
print("\n--- result ---")
for i in range(max(0, hit - 3), min(len(lines), hit + 3)):
    print(f"  {i + 1:>6} {lines[i].rstrip()}")
