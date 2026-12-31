"""Blue button on the canvas; remove the browser-page button entirely."""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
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
DASH = ROOT / "tools" / "dashboard.py"
OUT = ROOT / "runs" / "dashboard.html"

# --- canvas: make the button blue -------------------------------------------
text = CANVAS.read_text(encoding="utf-8")
lines = text.splitlines(keepends=True)
hit = next((i for i, l in enumerate(lines) if "Open in browser" in l), None)
if hit is None:
    print("  ?? canvas button not found")
else:
    url = re.search(r'window\.open\("([^"]+)"', lines[hit])
    if not url:
        print("  ?? url not found in the button line")
    else:
        indent = lines[hit][: len(lines[hit]) - len(lines[hit].lstrip())]
        shutil.copy2(CANVAS, CANVAS.with_suffix(".bak5"))
        lines[hit] = (
            f'{indent}<Button variant="secondary" '
            'style={{ background: "#2f6feb", color: "#ffffff", '
            'border: "1px solid #6ea0ff", fontWeight: 800 }} '
            f'onClick={{() => window.open("{url.group(1)}", "_blank")}}>'
            "\u2197 Open in browser</Button>\n"
        )
        CANVAS.write_text("".join(lines), encoding="utf-8")
        print(f"  ok  canvas button restyled blue at line {hit + 1}")

# --- browser page: drop the button ------------------------------------------
d = DASH.read_text(encoding="utf-8")
d, n_link = re.subn(r'\n<a id="open-browser".*?</a>', "", d, count=1, flags=re.S)
d, n_hook = re.subn(r"\n    finally:\n        add_browser_button\(\)\n", "\n", d, count=1)
DASH.write_text(d, encoding="utf-8")
print(f"  ok  template link removed: {n_link == 1}, hook removed: {n_hook == 1}")

subprocess.run([sys.executable, str(DASH)], cwd=ROOT)
html = OUT.read_text(encoding="utf-8") if OUT.is_file() else ""
print(f"  browser page still has a button: {'id=\"open-browser\"' in html}")
