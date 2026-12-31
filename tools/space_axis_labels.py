"""Space x-axis time labels by pixels so compressed clusters stop overlapping."""

from __future__ import annotations

import py_compile
import re
import shutil
import subprocess
import sys
from pathlib import Path

DASH = Path("tools/dashboard.py")
src = DASH.read_text(encoding="utf-8")

if "MIN_LABEL_GAP" in src:
    raise SystemExit("label spacing already patched")

OLD = '''    label_every = max(1, len(items) // max(1, plot_w // 70))
    previous_minute: int | None = None
    for index, ((minute, _), unit) in enumerate(zip(items, xs)):
        gap = 10_000 if previous_minute is None else minute - previous_minute
        previous_minute = minute
        if index and gap <= IDLE_COST and index % label_every:
            continue
        parts.append(
            f'<text x="{x_for(unit):.1f}" y="{H - 8}" text-anchor="middle" class="lbl">'
            f"{minute // 60:02d}:{minute % 60:02d}</text>"
        )
'''

NEW = '''    # A label is only worth drawing if it has room. Resume times and the very
    # first hand outrank ordinary hands, which are dropped when they would crowd.
    min_label_gap = 60.0
    candidates: list[tuple[int, int, float]] = []
    previous_minute: int | None = None
    for index, ((minute, _), unit) in enumerate(zip(items, xs)):
        gap = 10_000 if previous_minute is None else minute - previous_minute
        previous_minute = minute
        priority = 0 if (index == 0 or gap > IDLE_COST) else 1
        candidates.append((priority, index, x_for(unit)))

    placed: list[float] = []
    chosen: set[int] = set()
    for priority in (0, 1):
        for rank, index, x in candidates:
            if rank != priority or index in chosen:
                continue
            if any(abs(x - other) < min_label_gap for other in placed):
                continue
            placed.append(x)
            chosen.add(index)

    for index in sorted(chosen):
        minute = items[index][0]
        parts.append(
            f'<text x="{x_for(xs[index]):.1f}" y="{H - 8}" text-anchor="middle" class="lbl">'
            f"{minute // 60:02d}:{minute % 60:02d}</text>"
        )
'''

if OLD not in src:
    raise SystemExit("label loop not found")

backup = DASH.with_suffix(".py.bak")
shutil.copy2(DASH, backup)
DASH.write_text(src.replace(OLD, NEW, 1), encoding="utf-8")

try:
    py_compile.compile(str(DASH), doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(backup, DASH)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

print("rebuilding ...")
proc = subprocess.run([sys.executable, str(DASH)], capture_output=True, text=True)
print(proc.stdout.strip())
if proc.returncode:
    print(proc.stderr[-1500:])
    raise SystemExit(proc.returncode)

html = Path("runs/dashboard.html").read_text(encoding="utf-8")
xs = [float(v) for v in re.findall(
    r'<text x="([\d.]+)" y="222" text-anchor="middle" class="lbl">', html)]
print(f"time labels drawn: {len(xs)}")
if len(xs) > 1:
    gaps = [b - a for a, b in zip(xs, xs[1:])]
    print(f"smallest gap: {min(gaps):.1f}px")
    print(f"tightest labels: {[f'{x:.0f}' for x in xs][:12]}")
    print(f"no overlap: {min(gaps) >= 59.0}")
