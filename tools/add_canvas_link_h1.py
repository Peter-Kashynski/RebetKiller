"""Diagnose then place the browser link in the canvas title."""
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

print(f"canvas exists: {CANVAS.is_file()}")
if not CANVAS.is_file():
    raise SystemExit(1)

text = CANVAS.read_text(encoding="utf-8")
print(f"chars: {len(text)}")
print(f"already has link: {'open-browser' in text}")

for pat in ("<H1", "<h1", "</H1>", "</h1>", "export default function", "return ("):
    print(f"  {pat!r}: {text.find(pat)}")

shutil.copy2(CANVAS, CANVAS.with_suffix(".bak"))
print(f"backup written: {CANVAS.with_suffix('.bak').is_file()}")

head = re.search(r"<H1\b[^>]*>", text) or re.search(r"<h1\b[^>]*>", text)
if "open-browser" in text:
    print("link already present, nothing to do")
elif head:
    after_open = head.end()
    close_tag = "</H1>" if text.find("</H1>", after_open) != -1 else "</h1>"
    close = text.find(close_tag, after_open)
    insert_at = close + len(close_tag) if close != -1 else after_open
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
        '            color: "#ffffff",\n'
        '            fontWeight: 800,\n'
        '            fontSize: 12,\n'
        '            textDecoration: "none",\n'
        "          }}\n"
        "        >\n"
        "          \u2197 Open in browser\n"
        "        </a>"
    )
    text = text[:insert_at] + link + text[insert_at:]
    CANVAS.write_text(text, encoding="utf-8")
    print(f"LINK INSERTED at {insert_at}")
    print("\n--- result ---")
    print(text[max(0, head.start() - 100): insert_at + 340])
else:
    print("NO HEADING TAG FOUND — showing the component start instead:")
    comp = text.find("export default function")
    print(text[comp: comp + 700])
