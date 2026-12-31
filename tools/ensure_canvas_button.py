"""Ensure the blue browser button exists under the canvas title."""
from __future__ import annotations

import re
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
print(f"button present: {'Open in browser' in text}")

lines = text.splitlines(keepends=True)
title = next((i for i, l in enumerate(lines) if "<H1>" in l and "strategyName" in l), None)
print(f"title line: {title + 1 if title is not None else None}")

if "Open in browser" in text:
    print("  ok  nothing to do")
elif title is None:
    print("  ?? title line not found")
else:
    indent = lines[title][: len(lines[title]) - len(lines[title].lstrip())]
    shutil.copy2(CANVAS, CANVAS.with_suffix(".bak6"))
    lines.insert(
        title + 1,
        f'{indent}<Button variant="secondary" '
        'style={{ background: "#2f6feb", color: "#ffffff", '
        'border: "1px solid #6ea0ff", fontWeight: 800 }} '
        f'onClick={{() => window.open("{URL}", "_blank")}}>'
        "\u2197 Open in browser</Button>\n",
    )
    CANVAS.write_text("".join(lines), encoding="utf-8")
    print(f"  ok  inserted after line {title + 1}")
    print(f"  backup: {CANVAS.with_suffix('.bak6')}")
    print("\n--- result ---")
    for i in range(max(0, title - 2), min(len(lines), title + 8)):
        print(f"{i + 1:>6} {lines[i].rstrip()}")
