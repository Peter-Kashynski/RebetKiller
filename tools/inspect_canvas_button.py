"""Inspect the canvas Open-in-browser button and repoint it at localhost."""

from __future__ import annotations

from pathlib import Path

CANVAS = (
    Path.home()
    / ".cursor/projects/c-Users-glitter8831-OneDrive-Desktop-Projects-RebetKiller"
    / "canvases/strategy-profitability.canvas.tsx"
)
if not CANVAS.exists():
    hits = list((Path.home() / ".cursor/projects").glob(
        "*/canvases/strategy-profitability.canvas.tsx"))
    CANVAS = hits[0] if hits else None
if CANVAS is None:
    raise SystemExit("canvas not found")

src = CANVAS.read_text(encoding="utf-8")
idx = src.find("Open in browser")
print(f"canvas: {CANVAS}")
print(f"found at: {idx}")
if idx == -1:
    raise SystemExit("button text not found")

lo = max(0, idx - 700)
hi = min(len(src), idx + 400)
print("---- context ----")
print(src[lo:hi])
print("---- end ----")
