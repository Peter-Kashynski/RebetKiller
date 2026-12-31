"""Index hand identity so folding is O(n) instead of O(n^2)."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
import time
from pathlib import Path

SRC = Path("src/stats/strategy_pnl.py")
src = SRC.read_text(encoding="utf-8")

start = src.find("def _fold_account_copies(")
end = src.find("\n\n\ndef aggregate_strategy_pnl_paths(", start)
if start == -1 or end == -1:
    raise SystemExit("boundaries not found")

NEW = '''def _fold_account_copies(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Collapse the same hand logged by two accounts, tolerating clock skew."""
    groups: list[list[dict[str, Any]]] = []
    by_key: dict[tuple[str, float | None], list[int]] = {}
    for rec in rows:
        key = _hand_identity(rec)
        when = _parse_record_ts(rec)
        target: int | None = None
        if key is not None and when is not None:
            for index in by_key.get(key, ()):
                other = _parse_record_ts(groups[index][0])
                if other is None:
                    continue
                if abs((when - other).total_seconds()) <= HAND_MERGE_WINDOW_S:
                    target = index
                    break
        if target is None:
            groups.append([rec])
            if key is not None:
                by_key.setdefault(key, []).append(len(groups) - 1)
            continue
        groups[target].append(rec)
    return [_merge_hand_rows(group) for group in groups]
'''

backup = SRC.with_suffix(".py.bak")
shutil.copy2(SRC, backup)
SRC.write_text(src[:start] + NEW + src[end:], encoding="utf-8")

try:
    py_compile.compile(str(SRC), doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(backup, SRC)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

print("patched: fold is indexed")

sys.path.insert(0, str(Path.cwd()))
from src.config import ROOT
from src.stats.strategy_pnl import account_breakdown

t0 = time.time()
accts = account_breakdown(ROOT / "runs")
print(f"account_breakdown took {time.time() - t0:.1f}s, {len(accts)} accounts")
for name, a in accts.items():
    print(f"  {name}: hands={a.get('hands')} days={len(a.get('days') or [])}")

print("rebuilding data ...")
proc = subprocess.run(
    [sys.executable, "tools/strategy_profitability.py", "--update-canvas"],
    capture_output=True, text=True,
)
if proc.returncode:
    print(proc.stderr[-1200:])
    raise SystemExit(proc.returncode)

proc = subprocess.run([sys.executable, "tools/dashboard.py"], capture_output=True, text=True)
if proc.returncode:
    print(proc.stderr[-1200:])
    raise SystemExit(proc.returncode)

page = (ROOT / "runs" / "dashboard.html").read_text(encoding="utf-8")
print(f"acc divs: {page.count(chr(99) + 'lass=\"acc\"')}")
print(f"acc cards: {page.count('acc-card')}")
print(f"placeholders: {page.count('no hands yet')}")
