"""Team premium raises: always 75% pot. Drop the AA short-caller and blind-war overrides."""

from __future__ import annotations

import py_compile
import re
import shutil
import subprocess
import sys
from pathlib import Path

SRC = Path("src/decision/team_preflop.py")
TEST = Path("tests/test_aa_reraise.py")

src = SRC.read_text(encoding="utf-8")

def sub(label, old, new):
    global src
    n = src.count(old)
    if n != 1:
        raise SystemExit(f"{label}: expected 1 match, found {n}")
    src = src.replace(old, new, 1)

# 1. Both call sites of the AA helper -> the flat premium reraise pct.
sub(
    "call site (partner branch)",
    "        pct = _reraise_pct_vs_callers(snapshot, partner, bb, team)\n",
    "        pct = team.premium_reraise_pct_pot\n",
)
sub(
    "call site (fall-through)",
    "    pct = _reraise_pct_vs_callers(snapshot, partner, bb, team)\n",
    "    pct = team.premium_reraise_pct_pot\n",
)

# 2. The blind-war override branch.
sub(
    "blind-war branch",
    "        if _blind_war_spot(snapshot, bb):\n"
    "            return _raise_pct(\n"
    "                snapshot,\n"
    "                team.partner_3bet_pct_pot,\n"
    "                f\"{role_reason}_3bet_{team.partner_3bet_pct_pot}\",\n"
    "            )\n",
    "",
)

# 3. Remove the now-unused helpers.
def drop_func(text: str, name: str) -> str:
    pat = re.compile(r"\ndef " + re.escape(name) + r"\(.*?(?=\ndef |\nclass |\Z)", re.S)
    new, n = pat.subn("", text, count=1)
    if n != 1:
        raise SystemExit(f"could not remove {name} (matches={n})")
    return new

src = drop_func(src, "_reraise_pct_vs_callers")
src = drop_func(src, "_blind_war_spot")

for name in ("_reraise_pct_vs_callers", "_blind_war_spot"):
    if name in src:
        raise SystemExit(f"{name} still referenced after removal")

backup = SRC.with_suffix(".py.bak")
shutil.copy2(SRC, backup)
SRC.write_text(src, encoding="utf-8")

try:
    py_compile.compile(str(SRC), doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(backup, SRC)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

print("patched: premium raises always 75% (AA + blind-war overrides removed)")

# 4. Update the test that pinned the 50% AA behaviour.
t = TEST.read_text(encoding="utf-8")
OLD_T = (
    "    assert act.raise_pot_percent == 50\n"
    "    assert act.reason == \"team_premium_3bet_4bet_50\"\n"
)
NEW_T = (
    "    assert act.raise_pot_percent == 75\n"
    "    assert act.reason == \"team_premium_3bet_4bet_75\"\n"
)
if t.count(OLD_T) == 1:
    t = t.replace(OLD_T, NEW_T, 1)
    TEST.write_text(t, encoding="utf-8")
    print("patched: test_aa_shallow_caller_reraises_half now expects 75")
else:
    print("note: test expectation block not found - update it by hand")

proc = subprocess.run(
    [sys.executable, "-m", "pytest", "tests/test_aa_reraise.py", "-q"],
    capture_output=True, text=True,
)
print(proc.stdout.strip()[-1500:])
