"""Regenerate the dashboard and confirm the browser button landed."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DASH = ROOT / "tools" / "dashboard.py"
OUT = ROOT / "runs" / "dashboard.html"

text = DASH.read_text(encoding="utf-8")
print(f"  helper defined: {'def add_browser_button(' in text}")
print(f"  helper called:  {'add_browser_button()' in text}")
if "def add_browser_button(" not in text or "add_browser_button()" not in text:
    print("  -> the button patch never landed; dashboard.py needs it before regenerating")

subprocess.run([sys.executable, str(DASH)], cwd=ROOT)

if not OUT.is_file():
    raise SystemExit(f"  no output at {OUT}")
html = OUT.read_text(encoding="utf-8")
idx = html.find('id="open-browser"')
print(f"  button in output: {idx >= 0}")
if idx >= 0:
    print(f"  offset {idx} of {len(html)} (near the end, injected before </body>)")
    print("  " + html[max(0, idx - 60): idx + 120].replace("\n", " ")[:180])
print(f"\n  open: {OUT.resolve().as_uri()}")
