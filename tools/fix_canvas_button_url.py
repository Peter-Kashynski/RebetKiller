"""Canvas button: open the served dashboard, fall back to the file URI."""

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

OLD = 'onClick={() => window.open("file:///C:/Users/glitter8831/OneDrive/Desktop/Projects/RebetKiller/runs/dashboard.html", "_blank")}'
NEW = (
    'onClick={() => { const w = window.open("http://localhost:8765/dashboard.html", "_blank"); '
    'if (!w) window.open("file:///C:/Users/glitter8831/OneDrive/Desktop/Projects/RebetKiller/runs/dashboard.html", "_blank"); }}'
)

if OLD not in src:
    raise SystemExit("onClick not found")

backup = CANVAS.with_suffix(".tsx.bak")
backup.write_text(src, encoding="utf-8")
CANVAS.write_text(src.replace(OLD, NEW, 1), encoding="utf-8")
print(f"patched {CANVAS.name}")
print(f"backup: {backup.name}")
