"""Non-premium folding to the premium partner's raise: 3.0s."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

TIMING = Path("src/decision/timing.py")
MAIN = Path("src/main.py")

t = TIMING.read_text(encoding="utf-8")
m = MAIN.read_text(encoding="utf-8")

OLD_SIG = """    strategy: str | None = None,
) -> float:
"""
NEW_SIG = """    strategy: str | None = None,
    reason: str | None = None,
) -> float:
"""

OLD_TEAM = """        if strategy is not None and strategy.startswith("team_"):
            if kind == ActionKind.FOLD:
                return 0.0
            return random.uniform(1.0, 2.0)
"""
NEW_TEAM = """        if strategy is not None and strategy.startswith("team_"):
            if kind == ActionKind.FOLD:
                if reason is not None and "partner_premium" in reason:
                    return 3.0
                return 0.0
            return random.uniform(1.0, 2.0)
"""

OLD_CALL = """                act_ready_at = time.monotonic() + human_act_delay_s(
                    snap.street, action.kind, strategy=strategy
                )"""
NEW_CALL = """                act_ready_at = time.monotonic() + human_act_delay_s(
                    snap.street, action.kind, strategy=strategy, reason=action.reason
                )"""

for name, needle, hay in (
    ("signature", OLD_SIG, t),
    ("team block", OLD_TEAM, t),
    ("main call", OLD_CALL, m),
):
    if needle not in hay:
        raise SystemExit(f"{name} not found")

for p in (TIMING, MAIN):
    shutil.copy2(p, p.with_suffix(p.suffix + ".bak"))

TIMING.write_text(t.replace(OLD_SIG, NEW_SIG, 1).replace(OLD_TEAM, NEW_TEAM, 1), encoding="utf-8")
MAIN.write_text(m.replace(OLD_CALL, NEW_CALL, 1), encoding="utf-8")

try:
    py_compile.compile(str(TIMING), doraise=True)
    py_compile.compile(str(MAIN), doraise=True)
except py_compile.PyCompileError as exc:
    for p in (TIMING, MAIN):
        shutil.copy2(p.with_suffix(p.suffix + ".bak"), p)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

print("patched: 3.0s fold when reason contains partner_premium")

proc = subprocess.run(
    [sys.executable, "-m", "pytest", "tests", "-q", "-k", "timing or delay"],
    capture_output=True, text=True,
)
print(proc.stdout.strip()[-1200:])
