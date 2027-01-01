"""Force the defensive read inside _deepest_live_stack_bb only."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

SRC = Path("src/decision/pairs_ak_strategy.py")
src = SRC.read_text(encoding="utf-8")

print("occurrences of snapshot.partner_anchor:", src.count("snapshot.partner_anchor"))

start = src.find("def _deepest_live_stack_bb")
end = src.find("\n\ndef ", start + 1)
if start == -1 or end == -1:
    raise SystemExit("function boundaries not found")

body = src[start:end]
print("inside function:", body.count("snapshot.partner_anchor"))

if "snapshot.partner_anchor" not in body:
    print("already defensive")
else:
    new_body = body.replace(
        "snapshot.partner_anchor", 'getattr(snapshot, "partner_anchor", None)'
    )
    backup = SRC.with_suffix(".py.bak")
    shutil.copy2(SRC, backup)
    SRC.write_text(src[:start] + new_body + src[end:], encoding="utf-8")
    try:
        py_compile.compile(str(SRC), doraise=True)
    except py_compile.PyCompileError as exc:
        shutil.copy2(backup, SRC)
        raise SystemExit(f"compile failed, reverted:\n{exc}")
    print("patched")

for i, line in enumerate(SRC.read_text(encoding="utf-8").splitlines(), 1):
    if "partner_anchor" in line:
        print(f"  {i}: {line.strip()}")

proc = subprocess.run(
    [sys.executable, "-m", "pytest", "tests/test_qq_small_pair.py",
     "tests/test_team_preflop.py", "-q"],
    capture_output=True, text=True,
)
print(proc.stdout.strip()[-1200:])
