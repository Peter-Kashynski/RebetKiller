"""Add an Open-in-browser button beside Reload using the canvas Button."""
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

text = CANVAS.read_text(encoding="utf-8")
if "Open in browser" in text:
    print("  ok  already present")
    raise SystemExit(0)

lines = text.splitlines(keepends=True)
start = next(
    (i for i, l in enumerate(lines) if "export default function" in l), 0
)
target = None
for i in range(start, len(lines)):
    if "<Button" in lines[i] and "Reload" in "".join(lines[i: i + 6]):
        target = i
        break
if target is None:
    raise SystemExit("Reload button not found")

indent = lines[target][: len(lines[target]) - len(lines[target].lstrip())]
button = (
    f'{indent}<Button variant="secondary" '
    f'onClick={{() => window.open("{URL}", "_blank")}}>'
    "\u2197 Open in browser</Button>\n"
)

shutil.copy2(CANVAS, CANVAS.with_suffix(".bak4"))
lines.insert(target, button)
CANVAS.write_text("".join(lines), encoding="utf-8")

print(f"  ok  inserted at line {target + 1}")
print(f"  backup: {CANVAS.with_suffix('.bak4')}")
print("\n--- result ---")
for i in range(max(0, target - 6), min(len(lines), target + 10)):
    print(f"{i + 1:>6} {lines[i].rstrip()}")
