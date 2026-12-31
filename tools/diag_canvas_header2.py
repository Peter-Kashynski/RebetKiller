"""Show the Reload control and its surrounding header JSX."""
from __future__ import annotations

from pathlib import Path

CANVAS = (
    Path.home()
    / ".cursor"
    / "projects"
    / "c-Users-glitter8831-OneDrive-Desktop-Projects-RebetKiller"
    / "canvases"
    / "strategy-profitability.canvas.tsx"
)
text = CANVAS.read_text(encoding="utf-8")
start = text.find("export default function")
print(f"component at {start} of {len(text)}\n")

for needle in ("<Button", "reloadState", "Reload", "<H2", "<H3", "<Text"):
    idx = text.find(needle, start)
    print(f"  {needle!r}: {idx}")

pos = text.find("<Button", start)
if pos != -1:
    print("\n--- first Button in the component ---")
    print(text[max(0, pos - 700): pos + 500])
