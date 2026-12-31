"""Add an Open-in-browser link to the canvas header (JSX)."""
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

if not CANVAS.is_file():
    raise SystemExit(f"canvas not found: {CANVAS}")

text = CANVAS.read_text(encoding="utf-8")
print(f"canvas chars: {len(text)}")
if "open-browser" in text:
    print("  ok  link already present")
else:
    pos = text.find("RebetKiller P&L")
    if pos == -1:
        raise SystemExit("no 'RebetKiller P&L' heading found")
    close = text.find("</h1>", pos)
    if close == -1:
        raise SystemExit("heading is not a plain </h1>")
    end = close + len("</h1>")

    link = (
        "\n        <a\n"
        f'          href="{URL}"\n'
        '          target="_blank"\n'
        '          rel="noopener"\n'
        '          style={{\n'
        '            display: "inline-block",\n'
        '            marginLeft: 12,\n'
        '            padding: "6px 14px",\n'
        '            borderRadius: 8,\n'
        '            background: "#2f6feb",\n'
        '            color: "#fff",\n'
        '            fontWeight: 800,\n'
        '            fontSize: 12,\n'
        '            textDecoration: "none",\n'
        "          }}\n"
        "        >\n"
        "          \u2197 Open in browser\n"
        "        </a>"
    )
    shutil.copy2(CANVAS, CANVAS.with_suffix(".bak"))
    text = text[:end] + link + text[end:]
    CANVAS.write_text(text, encoding="utf-8")
    print(f"  ok  link inserted after the heading at {end}")
    print(f"  backup: {CANVAS.with_suffix('.bak')}")

print("\n--- region ---")
pos = text.find("RebetKiller P&L")
print(text[max(0, pos - 120): pos + 520])
print(f"\nurl: {URL}")
