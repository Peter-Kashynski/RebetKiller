"""Team timing = solo timing, except the non-premium fold to the premium raise: 3.0s."""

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

OLD_SIG = '''def human_act_delay_s(
    street: str,
    kind: ActionKind,
    *,
    strategy: str | None = None,
) -> float:
    """Street-timed delays; preflop fold is snap, preflop call/raise uses full preflop pause."""
    if street == "preflop":
        if strategy is not None and strategy.startswith("team_"):
            if kind == ActionKind.FOLD:
                # Premium held by the partner: pause so the fold reads deliberate.
                return 2.0
            return random.uniform(1.2, 2.6)
        if kind == ActionKind.FOLD:
            return random.uniform(0.0, 0.5)
'''

NEW_SIG = '''def _premium_raise_fold(strategy: str | None, reason: str | None) -> bool:
    """Non-premium folding because the premium partner raised."""
    if strategy is None or not strategy.startswith("team_"):
        return False
    if not reason:
        return False
    return reason.startswith("team_aggressor") and "fold" in reason


def human_act_delay_s(
    street: str,
    kind: ActionKind,
    *,
    strategy: str | None = None,
    reason: str | None = None,
) -> float:
    """Street-timed delays. Team plays the same timings as solo, except the
    non-premium folding to the premium partner's raise: 3.0s."""
    if street == "preflop":
        if kind == ActionKind.FOLD:
            if _premium_raise_fold(strategy, reason):
                return 3.0
            return random.uniform(0.0, 0.5)
'''

OLD_CALL = "human_act_delay_s(\n                    snap.street, action.kind, strategy=strategy\n                )"
NEW_CALL = "human_act_delay_s(\n                    snap.street, action.kind, strategy=strategy, reason=action.reason\n                )"

if OLD_SIG not in t:
    raise SystemExit("timing signature block not found")
if OLD_CALL not in m:
    raise SystemExit("main.py call site not found")

for p in (TIMING, MAIN):
    shutil.copy2(p, p.with_suffix(p.suffix + ".bak"))

TIMING.write_text(t.replace(OLD_SIG, NEW_SIG, 1), encoding="utf-8")
MAIN.write_text(m.replace(OLD_CALL, NEW_CALL, 1), encoding="utf-8")

try:
    py_compile.compile(str(TIMING), doraise=True)
    py_compile.compile(str(MAIN), doraise=True)
except py_compile.PyCompileError as exc:
    for p in (TIMING, MAIN):
        shutil.copy2(p.with_suffix(p.suffix + ".bak"), p)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

print("patched timing + main call site")

proc = subprocess.run(
    [sys.executable, "-m", "pytest", "tests", "-q", "-k", "timing or delay"],
    capture_output=True, text=True,
)
print(proc.stdout.strip()[-1500:])
