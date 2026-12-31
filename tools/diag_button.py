"""Show why the injection is not landing."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DASH = ROOT / "tools" / "dashboard.py"
OUT = ROOT / "runs" / "dashboard.html"

text = DASH.read_text(encoding="utf-8")
print(f"helper defined: {'def add_browser_button(' in text}")
print(f"helper referenced: {text.count('add_browser_button(')} occurrence(s)")

print("\n--- tail of dashboard.py ---")
for line in text.splitlines()[-14:]:
    print("  " + line)

html = OUT.read_text(encoding="utf-8") if OUT.is_file() else ""
print(f"\nhtml chars: {len(html)}")
for needle in ("<body", "</body>", ">Reload<", "Reload"):
    print(f"  {needle!r}: {html.find(needle)}")

idx = html.find("Reload")
if idx >= 0:
    print("\n--- around Reload ---")
    print(html[max(0, idx - 200): idx + 200])
