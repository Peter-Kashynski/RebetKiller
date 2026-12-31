"""Rename the canvas title to Dashboard and put the button beside it."""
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

title = next(
    (
        i
        for i, l in enumerate(lines)
        if "<H1>" in l and ("strategyName" in l or "Dashboard" in l)
    ),
    None,
)
print(f"title line: {title + 1 if title is not None else None}")
if title is None:
    raise SystemExit("title line not found")

button = next(
    (i for i in range(title, min(len(lines), title + 5)) if "Open in browser" in lines[i]),
    None,
)
print(f"button line: {button + 1 if button is not None else None}")
if button is None:
    raise SystemExit("button line not found")

url = re.search(r'window\.open\("([^"]+)"', lines[button])
if not url:
    raise SystemExit("url not found")

indent = lines[title][: len(lines[title]) - len(lines[title].lstrip())]
block = [
    f'{indent}<Row gap={{8}} align="center">\n',
    f"{indent}  <H1>Dashboard</H1>\n",
    f'{indent}  <Button variant="secondary" '
    'style={{ padding: "3px 9px", borderRadius: 6, fontSize: 11, lineHeight: 1.4, '
    'background: "#2f6feb", color: "#ffffff", '
    'border: "1px solid #6ea0ff", fontWeight: 800 }} '
    f'onClick={{() => window.open("{url.group(1)}", "_blank")}}>'
    "\u2197 Open in browser</Button>\n",
    f"{indent}</Row>\n",
]

shutil.copy2(CANVAS, CANVAS.with_suffix(".bak10"))
lines[title: button + 1] = block
with open(CANVAS, "w", encoding="utf-8", newline="") as fh:
    fh.write("".join(lines))

print(f"  ok  title renamed, button moved beside it (lines {title + 1}-{title + 4})")
print(f"  backup: {CANVAS.with_suffix('.bak10')}")
print("\n--- result ---")
for i in range(max(0, title - 3), min(len(lines), title + 8)):
    print(f"  {i + 1:>6} {lines[i].rstrip()}")
