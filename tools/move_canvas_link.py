"""Move the browser link from the strategy card heading to the page title."""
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
shutil.copy2(CANVAS, CANVAS.with_suffix(".bak2"))

# 1. remove the link that landed in the strategy card
pattern = re.compile(r'\n\s*<a\s+href="file:///[^"]+"\s+target="_blank".*?</a>', re.S)
text, removed = pattern.subn("", text, count=1)
print(f"removed misplaced link: {removed == 1}")

# 2. list every heading with its text so we can pick the page title
heads = [
    (m.start(), m.end(), text[m.end(): text.find("</H1>", m.end())])
    for m in re.finditer(r"<H1\b[^>]*>", text)
    if text.find("</H1>", m.end()) != -1
]
print(f"\nheadings found: {len(heads)}")
for i, (start, end, label) in enumerate(heads[:15]):
    print(f"  [{i}] at {start}: {label.strip()[:60]!r}")

target = next(
    (
        h
        for h in heads
        if re.search(r"RebetKiller|Profit|P&L", h[2], re.I)
    ),
    None,
)
if target is None:
    print("\nno title-like heading; nothing written")
    CANVAS.write_text(text, encoding="utf-8")
    raise SystemExit(0)

insert_at = text.find("</H1>", target[1]) + len("</H1>")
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
print(f"\nLINK PLACED after heading {target[2].strip()[:40]!r} at {insert_at}")
print("\n--- result ---")
print(text[max(0, target[0] - 160): insert_at + 340])
