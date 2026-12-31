"""Rewrite account_block cleanly: name, newest day only, no totals."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

DASH = Path("tools/dashboard.py")
src = DASH.read_text(encoding="utf-8")

start = src.find("def account_block(")
end = src.find("\n\ndef main(", start)
if start == -1 or end == -1:
    raise SystemExit("account_block boundaries not found")

print("current account_block:")
print(src[start:end][:900])

NEW = '''def account_block(accounts: dict) -> str:
    """One card per account for the newest day; the day picker toggles them."""
    if not accounts:
        return ""
    blocks: list[str] = []
    for name, acct in accounts.items():
        parts = ['<div class="acc">']
        parts.append(f'<h3 class="acc-name">{html.escape(name)}</h3>')
        for day in (acct.get("days") or [])[-1:]:
            net = day.get("profit_bb", 0.0)
            dcls = "pos" if net >= 0 else "neg"
            date = html.escape(day.get("date", ""))
            hands = day.get("hands", 0)
            parts.append(
                f'<section class="card acc-card" data-acc-day="{date}" hidden>'
                f'<h4>{date} <span class="{dcls}">{net:+.1f} bb</span></h4>'
                f'<div class="stats"><span>{hands} hands</span></div>'
                f"{chart(day)}</section>"
            )
        if len(parts) == 2:
            parts.append('<p class="empty">no hands yet</p>')
        parts.append("</div>")
        blocks.append("".join(parts))
    return (
        '<h2 class="sec">By account</h2><div class="accs">'
        + "".join(blocks)
        + "</div>"
    )
'''

backup = DASH.with_suffix(".py.bak")
shutil.copy2(DASH, backup)
DASH.write_text(src[:start] + NEW + src[end:], encoding="utf-8")

try:
    py_compile.compile(str(DASH), doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(backup, DASH)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

proc = subprocess.run([sys.executable, str(DASH)], capture_output=True, text=True)
if proc.returncode:
    print(proc.stderr[-1200:])
    raise SystemExit(proc.returncode)

page = Path("runs/dashboard.html").read_text(encoding="utf-8")
print(f"acc divs: {page.count(chr(99) + 'lass=\"acc\"')}")
print(f"acc cards: {page.count('acc-card')}")
print(f"placeholders: {page.count('no hands yet')}")
print(f"all-time in page: {page.count('all-time')}")
print(f"two-column rule: {'repeat(2,minmax(0,1fr))' in page}")
