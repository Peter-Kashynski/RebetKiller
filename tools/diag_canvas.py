"""Locate the canvas component markup."""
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

print(f"chars: {len(text)}\n")
for needle in ("<h1", "Reload", "return (", "export default", "function ", "P&L", "Profit"):
    idx = text.find(needle)
    print(f"{needle!r}: {idx}")

print("\n--- first 1800 chars ---")
print(text[:1800])

for needle in ("<h1", "Reload"):
    idx = text.find(needle)
    if idx != -1:
        print(f"\n--- around {needle!r} ---")
        print(text[max(0, idx - 350): idx + 350])
