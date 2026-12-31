"""Inspect the template and whether the file is being regenerated behind us."""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DASH = ROOT / "tools" / "dashboard.py"
OUT = ROOT / "runs" / "dashboard.html"

text = DASH.read_text(encoding="utf-8")
print(f"body literal in source: {text.find('<body')}")
print(f"button in source template: {'id=\"open-browser\"' in text}")
print(f"entry hook in source: {'if __name__ == \"__main__\":' in text}")
print(f"helper referenced: {text.count('add_browser_button(')}")

pos = text.find("<body")
if pos != -1:
    print("\n--- source around <body ---")
    print(text[max(0, pos - 260): pos + 260])

before = OUT.stat().st_mtime if OUT.is_file() else 0.0
subprocess.run([sys.executable, str(DASH)], cwd=ROOT, capture_output=True)
after = OUT.stat().st_mtime if OUT.is_file() else 0.0
html = OUT.read_text(encoding="utf-8") if OUT.is_file() else ""
print(f"\nbutton right after a run: {'id=\"open-browser\"' in html}")
print(f"mtime changed by our run: {after != before}")

time.sleep(3.0)
html2 = OUT.read_text(encoding="utf-8") if OUT.is_file() else ""
print(f"button 3s later: {'id=\"open-browser\"' in html2}")
print(f"file changed again on its own: {OUT.stat().st_mtime != after}")
