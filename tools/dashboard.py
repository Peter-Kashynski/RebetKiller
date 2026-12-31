"""Static HTML P&L dashboard built from runs/strategy_pnl_dashboard.json."""

from __future__ import annotations

import html
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import ROOT

DATA = ROOT / "runs" / "strategy_pnl_dashboard.json"
OUT = ROOT / "runs" / "dashboard.html"

W, H = 900, 230
PAD_L, PAD_R, PAD_T, PAD_B = 58, 14, 12, 26
# Width units charged for a quiet stretch, whatever its real length.
IDLE_COST = 20.0


def minutes(clock: str | None) -> int | None:
    if not clock or not isinstance(clock, str):
        return None
    try:
        hh, mm = clock.split(":")
        return int(hh) * 60 + int(mm)
    except ValueError:
        return None


def ticks(lo: float, hi: float) -> list[float]:
    span = hi - lo
    return [lo + span * i / 4 for i in range(5)]


def _compress_units(
    minutes_seq: list[int], tail: int, idle: float = IDLE_COST
) -> tuple[list[float], float]:
    """Map hand minutes onto an axis where any gap costs at most `idle`."""
    units: list[float] = []
    cursor = 0.0
    previous: int | None = None
    for minute in minutes_seq:
        if previous is not None:
            cursor += min(minute - previous, idle)
        units.append(cursor)
        previous = minute
    if tail > 0:
        cursor += min(tail, idle)
    return units, max(cursor, 1.0)


def chart(day: dict) -> str:
    values = day.get("cumulative_bb") or []
    times = day.get("times") or []
    start = minutes(day.get("time_start"))
    end = minutes(day.get("time_end"))
    if not values or start is None or end is None:
        return '<p class="empty">no timed hands</p>'

    by_minute: dict[int, float] = {}
    pairs = [(minutes(stamp), value) for stamp, value in zip(times, values)]
    for minute, value in sorted(
        (pair for pair in pairs if pair[0] is not None), key=lambda pair: pair[0]
    ):
        by_minute[minute] = value
    items = sorted(by_minute.items())
    if not items:
        return '<p class="empty">no timed hands</p>'

    tail = max(0, end - items[-1][0])
    xs, span = _compress_units([minute for minute, _ in items], tail)

    lo = min(0.0, min(values))
    hi = max(0.0, max(values))
    if hi - lo < 8:
        lo -= 4
        hi += 4
    lo, hi = lo - 1, hi + 1
    y_span = hi - lo

    plot_w = W - PAD_L - PAD_R
    plot_h = H - PAD_T - PAD_B

    def x_for(unit: float) -> float:
        return PAD_L + (unit / span) * plot_w

    def y_for(value: float) -> float:
        return PAD_T + plot_h - (value - lo) / y_span * plot_h

    points: list[str] = []
    last = values[0]
    for index, ((_, value), unit) in enumerate(zip(items, xs)):
        if index > 0:
            points.append(f"{x_for(unit):.1f},{y_for(last):.1f}")
        points.append(f"{x_for(unit):.1f},{y_for(value):.1f}")
        last = value
    if tail > 0:
        points.append(f"{x_for(span):.1f},{y_for(last):.1f}")

    parts = [f'<svg viewBox="0 0 {W} {H}" class="chart">']
    for tick in ticks(lo, hi):
        y = y_for(tick)
        parts.append(
            f'<line x1="{PAD_L}" x2="{W - PAD_R}" y1="{y:.1f}" y2="{y:.1f}" class="grid"/>'
        )
        parts.append(
            f'<text x="{PAD_L - 8}" y="{y + 4:.1f}" text-anchor="end" class="lbl">{tick:.0f} bb</text>'
        )
    zero = y_for(0)
    parts.append(
        f'<line x1="{PAD_L}" x2="{W - PAD_R}" y1="{zero:.1f}" y2="{zero:.1f}" class="zero"/>'
    )
    if points:
        parts.append(f'<polyline points="{" ".join(points)}" class="line"/>')

    # A label is only worth drawing if it has room. Resume times and the very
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
    parts.append("</svg>")
    return "".join(parts)


def gallery(wins: list[dict]) -> str:
    if not wins:
        return ""
    blocks = []
    for rank, win in enumerate(wins, start=1):
        shot = win.get("screenshot_data_url") or ""
        hand = win.get("hand_number")
        bb = win.get("profit_bb", 0)
        pot = win.get("hand_max_pot", 0)
        stamp = _eastern_clock(win.get("ts"))
        # Plain text for the viewer, marked-up copy for the tile.
        text_parts = [f"hand {hand}", f"{bb:+.1f} bb", f"pot {pot:.2f}"]
        if stamp:
            text_parts.append(f"taken {stamp}")
        cap_text = " \u00b7 ".join(text_parts)
        cap_html = (
            f"hand {hand} \u00b7 <span class=\"bb\">{bb:+.1f} bb</span> \u00b7 "
            f"pot {pot:.2f}"
        )
        if stamp:
            cap_html += f" \u00b7 taken {stamp}"
        img = (
            f'<img src="{shot}" alt="{html.escape(cap_text)}" loading="lazy">'
            if shot
            else ""
        )
        blocks.append(
            f'<figure class="tile" data-full="{shot}" '
            f'data-cap="{html.escape(cap_text)}">'
            f'<span class="rank">#{rank}</span>{img}'
            f'<figcaption class="cap">{cap_html}</figcaption></figure>'
        )
    return '<div class="gallery">' + "".join(blocks) + "</div>"


def _eastern_clock(ts: str | None) -> str | None:
    """Capture time as a US Eastern clock label, or None."""
    if not ts:
        return None
    try:
        when = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    try:
        from zoneinfo import ZoneInfo

        tz = ZoneInfo("America/New_York")
    except Exception:
        tz = timezone(timedelta(hours=-5))
    local = when.astimezone(tz)
    hour = local.hour % 12 or 12
    return f"{hour}:{local.minute:02d} {local.strftime('%p')} ET"


LIGHTBOX_HTML = """
<div id="lightbox">
  <img id="lb-img" alt="">
  <div class="bar">
    <button id="lb-prev">Prev</button>
    <span id="lb-cap"></span>
    <button id="lb-next">Next</button>
    <button id="lb-close">Close</button>
  </div>
</div>
"""

LIGHTBOX_JS = """
(function () {
  const box = document.getElementById("lightbox");
  const pic = document.getElementById("lb-img");
  const cap = document.getElementById("lb-cap");
  const prev = document.getElementById("lb-prev");
  const next = document.getElementById("lb-next");
  let tiles = [];
  let idx = -1;

  function show(i) {
    if (i < 0 || i >= tiles.length) return;
    idx = i;
    pic.src = tiles[i].dataset.full;
    cap.textContent = tiles[i].dataset.cap;
    prev.disabled = i === 0;
    next.disabled = i === tiles.length - 1;
    box.classList.add("open");
  }

  function close() {
    box.classList.remove("open");
    pic.src = "";
    idx = -1;
  }

  document.addEventListener("click", (e) => {
    const tile = e.target.closest(".tile");
    if (tile) {
      tiles = Array.from(document.querySelectorAll(".tile")).filter((t) => t.dataset.full);
      show(tiles.indexOf(tile));
      return;
    }
    if (e.target.closest("#lb-close") || e.target === box) close();
    else if (e.target.closest("#lb-prev")) show(idx - 1);
    else if (e.target.closest("#lb-next")) show(idx + 1);
  });

  document.addEventListener("keydown", (e) => {
    if (!box.classList.contains("open")) return;
    if (e.key === "Escape") close();
    else if (e.key === "ArrowLeft") show(idx - 1);
    else if (e.key === "ArrowRight") show(idx + 1);
  });
})();
"""


def day_block(day: dict, wins: list[dict]) -> str:
    net = day.get("profit_bb", 0.0)
    cls = "pos" if net >= 0 else "neg"
    return f"""
<section class="card" id="{html.escape(day['date'])}">
  <h2>{html.escape(day['date'])} <span class="{cls}">{net:+.1f} bb</span></h2>
  <div class="stats">
    <span>{day.get('hands', 0)} hands</span>
    <span>{day.get('wins', 0)} won / {day.get('losses', 0)} lost</span>
    <span>{day.get('bb_per_100') if day.get('bb_per_100') is not None else '?'} bb/100</span>
    <span>${day.get('profit_usd', 0):.2f}</span>
  </div>
  {chart(day)}
  {gallery(wins)}
</section>"""


def account_block(accounts: dict) -> str:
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


def main() -> int:
    if not DATA.is_file():
        print(f"missing {DATA} ? run: python tools\\strategy_profitability.py --update-canvas")
        return 1
    data = json.loads(DATA.read_text(encoding="utf-8"))
    days = list(reversed(data.get("daily") or []))
    wins = data.get("daily_top_wins") or {}
    total = sum(d.get("profit_bb", 0.0) for d in days)
    total_usd = sum(d.get("profit_usd", 0.0) for d in days)
    dates = sorted(d["date"] for d in days)
    newest = dates[-1] if dates else ""
    picker = (
        '<div class="daybar"><label for="day-pick">Day</label>'
        f'<input type="date" id="day-pick" value="{html.escape(newest)}"'
        f' min="{html.escape(dates[0] if dates else "")}" max="{html.escape(newest)}">'
        '<button type="button" id="day-today">Today</button>'
        f'<span id="day-label">{html.escape(newest or "no hands")}</span>'
        "</div>"
    )
    body = "".join(day_block(d, wins.get(d["date"], [])) for d in days)
    accounts = data.get("accounts") or {}
    if not accounts:
        try:
            from src.stats.strategy_pnl import account_breakdown

            accounts = account_breakdown(ROOT / "runs")
        except Exception as exc:
            print(f"account breakdown failed: {exc}")
    account_html = account_block(accounts)
    lightbox = LIGHTBOX_HTML
    lightbox_js = LIGHTBOX_JS
    day_js = """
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
    document.querySelectorAll(".acc-card").forEach(function (card) {
      card.hidden = card.dataset.accDay !== date;
    });
  }
  show(newest);
  pick.addEventListener("change", function () { if (pick.value) show(pick.value); });
  today.addEventListener("click", function () { show(newest); });
})();
"""
    page = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Dashboard</title>
<style>
body{{background:#14161a;color:#d8dde4;font:14px system-ui,sans-serif;margin:0;padding:20px}}
h1{{font-size:20px;margin:0 0 4px}} h2{{font-size:15px;margin:0 0 8px}}
.card{{background:#1b1e24;border:1px solid #272c34;border-radius:10px;padding:14px;margin:0 0 16px}}
.stats{{display:flex;gap:18px;color:#8b95a3;font-size:12px;margin-bottom:10px}}
.chart{{width:100%;height:230px}}
.grid{{stroke:#2b313a;stroke-width:1}} .zero{{stroke:#5a636f;stroke-dasharray:5 5}}
.line{{fill:none;stroke:#4da3ff;stroke-width:2}}
.lbl{{fill:#8b95a3;font-size:12px}}
.pos{{color:#4ec97a}} .neg{{color:#e2616a}}
.gallery{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px;margin-top:12px}}
.tile{{position:relative;margin:0;padding:0;border:1px solid #272c34;border-radius:10px;overflow:hidden;background:#101216;cursor:zoom-in;display:block;text-align:left}}
.tile img{{width:100%;aspect-ratio:16/9;object-fit:cover;display:block;transition:transform .15s ease}}
.tile:hover img{{transform:scale(1.03)}}
.tile .cap{{position:absolute;inset:auto 0 0 0;padding:20px 10px 8px;font-size:12px;color:#d8dde4;background:linear-gradient(to top,rgba(8,9,11,.92),rgba(8,9,11,0))}}
.tile .rank{{position:absolute;top:8px;left:8px;background:rgba(8,9,11,.8);border:1px solid #333a44;border-radius:6px;padding:1px 6px;font-size:11px;color:#8b95a3}}
.tile .bb{{color:#4ec97a;font-weight:600}}
#lightbox{{position:fixed;inset:0;background:rgba(6,7,9,.95);display:none;flex-direction:column;align-items:center;justify-content:center;z-index:50;padding:20px}}
#lightbox.open{{display:flex}}
#lightbox img{{max-width:100%;max-height:calc(100vh - 110px);border-radius:10px;object-fit:contain}}
#lightbox .bar{{display:flex;gap:14px;align-items:center;margin-top:12px;font-size:12px;color:#8b95a3}}
#lightbox button{{background:#1b1e24;color:#d8dde4;border:1px solid #333a44;border-radius:8px;padding:6px 12px;cursor:pointer;font:inherit}}
#lightbox button:disabled{{opacity:.35;cursor:default}}
nav a{{color:#8b95a3;margin-right:10px;font-size:12px}}
.daybar{{display:flex;align-items:center;gap:10px;margin:0 0 16px;font-size:12px;color:#8b95a3}}
.daybar input{{background:#1b1e24;color:#d8dde4;border:1px solid #333a44;border-radius:8px;padding:5px 8px;font:inherit}}
.daybar input::-webkit-calendar-picker-indicator{{filter:invert(.75);cursor:pointer}}
.daybar button{{background:#1b1e24;color:#d8dde4;border:1px solid #333a44;border-radius:8px;padding:5px 10px;cursor:pointer;font:inherit}}
.daybar button:hover{{border-color:#4da3ff}}
#day-label{{color:#d8dde4}}
.sec{{font-size:15px;margin:22px 0 10px}}
.accs{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin-bottom:20px}}
@media (max-width:900px){{.accs{{grid-template-columns:1fr}}}}
.acc{{background:#171a20;border:1px solid #272c34;border-radius:10px;padding:12px}}
.acc-name{{font-size:13px;margin:0 0 10px;display:flex;justify-content:space-between;gap:10px;color:#d8dde4}}
.acc-total{{font-size:12px;font-weight:400}}
.acc h4{{font-size:12px;margin:0 0 6px;color:#8b95a3;font-weight:500}}
.acc .card{{margin:0 0 10px}}
section.card[hidden]{{display:none}}
.empty{{color:#8b95a3}}
</style></head><body>
<h1>Dashboard</h1>
<nav>{picker}</nav>
{body}
{account_html}
{lightbox}
<script>{lightbox_js}</script>
<script>{day_js}</script>
</body></html>"""
    OUT.write_text(page, encoding="utf-8")
    print(f"wrote {OUT}")
    return 0




def add_browser_button(path: Path | None = None) -> None:
    """Aim the dashboard's browser button at this file and make it open a tab."""
    target = path or Path(__file__).resolve().parents[1] / "runs" / "dashboard.html"
    if not target.is_file():
        return
    html = target.read_text(encoding="utf-8")
    url = target.resolve().as_uri()

    if 'id="open-browser"' in html:
        html = html.replace('href="dashboard.html"', f'href="{url}"')
        html = html.replace('href="#"', f'href="{url}"')
    else:
        block = (
            '\n<a id="open-browser" href="' + url + '" target="_blank" rel="noopener"\n'
            '   style="display:inline-block;margin:10px 0 4px;padding:9px 18px;'
            'border-radius:8px;background:#2f6feb;color:#fff;border:1px solid #6ea0ff;'
            'font:800 13px/1.2 ui-sans-serif,system-ui,sans-serif;text-decoration:none">'
            '&#8599; Open in browser</a>'
        )
        anchor = "<h1>Dashboard</h1>"
        if anchor in html:
            html = html.replace(anchor, anchor + block, 1)
        else:
            body = html.find("<body")
            if body == -1:
                return
            end = html.find(">", body) + 1
            html = html[:end] + block + html[end:]

    if 'id="open-browser-toast"' not in html:
        script = """
<div id="open-browser-toast" style="position:fixed;top:16px;left:50%;
   transform:translateX(-50%);z-index:9999;padding:9px 14px;border-radius:8px;
   background:#24303f;color:#e8eef7;font:600 12px/1.3 ui-sans-serif,system-ui,sans-serif;
   display:none"></div>
<script>
(function () {
  var btn = document.getElementById("open-browser");
  var toast = document.getElementById("open-browser-toast");
  if (!btn) return;
  var url = btn.href;
  function say(msg) {
    toast.textContent = msg;
    toast.style.display = "block";
    setTimeout(function () { toast.style.display = "none"; }, 5000);
  }
  btn.addEventListener("click", function (ev) {
    if (window.location.protocol === "file:") return;
    ev.preventDefault();
    var win = window.open(url, "_blank");
    if (win) return;
    if (navigator.clipboard) {
      navigator.clipboard.writeText(url).then(function () {
        say("Viewer blocked it - path copied, paste it into your browser");
      });
    } else {
      say("Viewer blocked it - open " + url);
    }
  });
})();
</script>
"""
        if "</body>" in html:
            html = html.replace("</body>", script + "\n</body>", 1)
        else:
            html += script
    target.write_text(html, encoding="utf-8")

if __name__ == "__main__":
    _exit_code = 0
    try:
        main()
    except SystemExit as _exc:
        _exit_code = _exc.code if isinstance(_exc.code, int) else 0
    raise SystemExit(_exit_code)
