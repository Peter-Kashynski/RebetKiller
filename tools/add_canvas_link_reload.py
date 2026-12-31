"""Place the browser link beside the Reload button."""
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
if "open-browser" in text:
    print("  ok  already present")
    raise SystemExit(0)

start = text.find("export default function")
pos = text.find("<Button", start)
while pos != -1 and "Reload" not in text[pos: pos + 220]:
    pos = text.find("<Button", pos + 1)
if pos == -1:
    raise SystemExit("no Reload button found")

link = (
    '          <a\n'
    f'            href="{URL}"\n'
    '            target="_blank"\n'
    '            rel="noopener"\n'
    '            style={{\n'
    '              display: "inline-block",\n'
    '              padding: "6px 12px",\n'
    '              borderRadius: 6,\n'
    '              background: "#2f6feb",\n'
    '              color: "#ffffff",\n'
    '              fontWeight: 800,\n'
    '              fontSize: 12,\n'
    '              lineHeight: "20px",\n'
    '              textDecoration: "none",\n'
    "            }}\n"
    "          >\n"
    "            \u2197 Open in browser\n"
    "          </a>\n"
)

shutil.copy2(CANVAS, CANVAS.with_suffix(".bak3"))
text = text[:pos] + link + text[pos:]
CANVAS.write_text(text, encoding="utf-8")

print(f"  ok  link inserted before the Reload button at {pos}")
print(f"  backup: {CANVAS.with_suffix('.bak3')}")
print("\n--- result ---")
print(text[pos - 320: pos + 620])
