"""Show the canvas header JSX."""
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
print(text[2196300:2198000])
