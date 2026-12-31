"""Remove the misplaced copies and put the button under the page title."""
from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANVAS = (
    Path.home()
    / ".cursor"
    / "projects"
    / "c-Users-glitter8831-OneDrive-Desktop-Projects-RebetKiller"
    / "canvases"
    / "strategy-profitability.canvas.tsx"
)
URL = (ROOT / "runs" / "dashboard.html").resolve().as_uri()

with open(CANVAS, encoding="utf-8", newline="") as fh:
    lines = fh.read().splitlines(keepends=True)

out: list[str] = []
dropping = False
for line in lines:
    stripped = line.strip()
    if dropping:
        if stripped == "</a>":
            dropping = False
        continue
    if stripped == "<a" and "href=" not in line:
        dropping = True
        continue
    if "Open in browser" in line:
        continue
    out.append(line)

print(f"lines before: {len(lines)}, after cleanup: {len(out)}")

title = next(
    (
        i
        for i, l in enumerate(out)
        if l.strip().startswith("<H1>") and "strategyName" in l
    ),
    None,
)
print(f"title line: {title + 1 if title is not None else None}")
if title is None:
    raise SystemExit("no {strategyName} H1 found")

indent = out[title][: len(out[title]) - len(out[title].lstrip())]
button = (
    f'{indent}<Button variant="secondary" '
    'style={{ background: "#2f6feb", color: "#ffffff", '
    'border: "1px solid #6ea0ff", fontWeight: 800 }} '
    f'onClick={{() => window.open("{URL}", "_blank")}}>'
    "\u2197 Open in browser</Button>\n"
)
out.insert(title + 1, button)

shutil.copy2(CANVAS, CANVAS.with_suffix(".bak8"))
with open(CANVAS, "w", encoding="utf-8", newline="") as fh:
    fh.write("".join(out))

print(f"\nINSERTED under the title at line {title + 2}")
print(f"backup: {CANVAS.with_suffix('.bak8')}")
print("\n--- result ---")
for i in range(max(0, title - 3), min(len(out), title + 8)):
    print(f"  {i + 1:>6} {out[i].rstrip()}")
