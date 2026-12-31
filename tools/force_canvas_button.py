"""Put the browser button under the canvas title, unconditionally."""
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
    text = fh.read()

print(f"chars: {len(text)}")
print(f"has button already: {'Open in browser' in text}")
print(f"'</H1>' at: {text.find('</H1>')}")

lines = text.splitlines(keepends=True)
idx = next((i for i, l in enumerate(lines) if "</H1>" in l), None)
print(f"line with </H1>: {idx + 1 if idx is not None else None}")
if idx is not None:
    for i in range(max(0, idx - 3), min(len(lines), idx + 4)):
        print(f"  {i + 1:>6} {lines[i].rstrip()!r}")

if idx is None:
    raise SystemExit("no </H1> line; paste the above and I'll re-anchor")

indent = lines[idx][: len(lines[idx]) - len(lines[idx].lstrip())]
button = (
    f'{indent}<Button variant="secondary" '
    'style={{ background: "#2f6feb", color: "#ffffff", '
    'border: "1px solid #6ea0ff", fontWeight: 800 }} '
    f'onClick={{() => window.open("{URL}", "_blank")}}>'
    "\u2197 Open in browser</Button>\n"
)

shutil.copy2(CANVAS, CANVAS.with_suffix(".bak7"))
lines.insert(idx + 1, button)
with open(CANVAS, "w", encoding="utf-8", newline="") as fh:
    fh.write("".join(lines))

print(f"\nINSERTED at line {idx + 2}")
print(f"backup: {CANVAS.with_suffix('.bak7')}")
print("\n--- result ---")
for i in range(max(0, idx - 2), min(len(lines), idx + 6)):
    print(f"  {i + 1:>6} {lines[i].rstrip()}")
