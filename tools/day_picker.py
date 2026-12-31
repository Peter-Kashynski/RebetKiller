"""Replace the day-link strip with one day at a time and a calendar picker."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

DASH = Path("tools/dashboard.py")
src = DASH.read_text(encoding="utf-8")

if 'id="day-pick"' in src:
    raise SystemExit("day picker already present")

OLD_LINKS = '''    links = " ".join(
        f'<a href="#{html.escape(d["date"])}">{html.escape(d["date"][5:])}</a>' for d in days
    )
'''

NEW_LINKS = '''    dates = sorted(d["date"] for d in days)
    newest = dates[-1] if dates else ""
    picker = (
        '<div class="daybar"><label for="day-pick">Day</label>'
        f'<input type="date" id="day-pick" value="{html.escape(newest)}"'
        f' min="{html.escape(dates[0] if dates else "")}" max="{html.escape(newest)}">'
        '<button type="button" id="day-today">Today</button>'
        f'<span id="day-label">{html.escape(newest or "no hands")}</span>'
        "</div>"
    )
'''

DAY_JS = '''    day_js = """
(function () {
  var pick = document.getElementById("day-pick");
  var label = document.getElementById("day-label");
  var today = document.getElementById("day-today");
  var cards = Array.prototype.slice.call(document.querySelectorAll("section.card"));
  if (!cards.length || !pick) return;
  var newest = cards.reduce(function (best, card) {
    return card.id > best ? card.id : best;
  }, cards[0].id);
  function show(date) {
    var hit = false;
    cards.forEach(function (card) {
      var on = card.id === date;
      card.hidden = !on;
      if (on) hit = true;
    });
    pick.value = date;
    label.textContent = hit ? date : date + " - no hands";
  }
  show(newest);
  pick.addEventListener("change", function () { if (pick.value) show(pick.value); });
  today.addEventListener("click", function () { show(newest); });
})();
"""
'''

CSS_ANCHOR = "nav a{{color:#8b95a3;margin-right:10px;font-size:12px}}"
CSS_ADD = CSS_ANCHOR + """
.daybar{{display:flex;align-items:center;gap:10px;margin:0 0 16px;font-size:12px;color:#8b95a3}}
.daybar input{{background:#1b1e24;color:#d8dde4;border:1px solid #333a44;border-radius:8px;padding:5px 8px;font:inherit}}
.daybar input::-webkit-calendar-picker-indicator{{filter:invert(.75);cursor:pointer}}
.daybar button{{background:#1b1e24;color:#d8dde4;border:1px solid #333a44;border-radius:8px;padding:5px 10px;cursor:pointer;font:inherit}}
.daybar button:hover{{border-color:#4da3ff}}
#day-label{{color:#d8dde4}}
section.card[hidden]{{display:none}}"""

JS_ANCHOR = "<script>{lightbox_js}</script>"
JS_ADD = JS_ANCHOR + "\n<script>{day_js}</script>"

JS_DEF_ANCHOR = "    lightbox_js = LIGHTBOX_JS\n"

steps = [
    ("nav strip", OLD_LINKS, NEW_LINKS),
    ("picker hook", "<nav>{links}</nav>", "<nav>{picker}</nav>"),
    ("css", CSS_ANCHOR, CSS_ADD),
    ("js call", JS_ANCHOR, JS_ADD),
    ("js body", JS_DEF_ANCHOR, JS_DEF_ANCHOR + DAY_JS),
]

missing = [name for name, old, _ in steps if old not in src]
if missing:
    raise SystemExit(f"anchors missing: {missing}")

backup = DASH.with_suffix(".py.bak")
shutil.copy2(DASH, backup)

patched = src
for name, old, new in steps:
    patched = patched.replace(old, new, 1)
    print(f"patched: {name}")

DASH.write_text(patched, encoding="utf-8")
try:
    py_compile.compile(str(DASH), doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(backup, DASH)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

print("\nrebuilding ...")
proc = subprocess.run([sys.executable, str(DASH)], capture_output=True, text=True)
print(proc.stdout.strip())
if proc.returncode:
    print(proc.stderr[-1500:])
    raise SystemExit(proc.returncode)

html = Path("runs/dashboard.html").read_text(encoding="utf-8")
print(f"date input present: {'type=\"date\"' in html}")
print(f"old day links gone: {'<a href=\"#12-' not in html}")
print(f"day sections rendered: {html.count('<section class=\"card\"')}")
