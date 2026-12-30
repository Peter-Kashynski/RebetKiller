"""Static HTML P&L dashboard built from runs/strategy_pnl_dashboard.json."""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import ROOT

DATA = ROOT / "runs" / "strategy_pnl_dashboard.json"
OUT = ROOT / "runs" / "dashboard.html"

W, H = 900, 230
PAD_L, PAD_R, PAD_T, PAD_B = 58, 14, 12, 26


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


def chart(day: dict) -> str:
    values = day.get("cumulative_bb") or []
    times = day.get("times") or []
    start = minutes(day.get("time_start"))
    end = minutes(day.get("time_end"))
    if not values or start is None or end is None:
        return '<p class="empty">no timed hands</p>'
    lo = min(0.0, min(values))
    hi = max(0.0, max(values))
    if hi - lo < 8:
        lo -= 4
        hi += 4
    lo, hi = lo - 1, hi + 1
    span = hi - lo

    plot_w = W - PAD_L - PAD_R
    plot_h = H - PAD_T - PAD_B
    total = max(end - start, 1)

    def x_for(minute: int) -> float:
        return PAD_L + (minute - start) / total * plot_w

    def y_for(value: float) -> float:
        return PAD_T + plot_h - (value - lo) / span * plot_h

    by_minute = {}
    pairs = [(minutes(stamp), value) for stamp, value in zip(times, values)]
    for minute, value in sorted(
        (pair for pair in pairs if pair[0] is not None), key=lambda pair: pair[0]
    ):
        by_minute[minute] = value
    points = []
    last = values[0]
    for minute in range(start, end + 3):
        if minute in by_minute:
            last = by_minute[minute]
        points.append(f"{x_for(minute):.1f},{y_for(last):.1f}")

    step = 30 if total < 360 else 60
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
    for minute in range(start, end + 1, step):
        parts.append(
            f'<text x="{x_for(minute):.1f}" y="{H - 8}" text-anchor="middle" class="lbl">'
            f"{minute // 60:02d}:{minute % 60:02d}</text>"
        )
    parts.append("</svg>")
    return "".join(parts)


def gallery(wins: list[dict]) -> str:
    if not wins:
        return ""
    blocks = []
    for win in wins:
        shot = win.get("screenshot_data_url")
        cap = (
            f'hand {win.get("hand_number")} ? {win.get("profit_bb", 0):+.1f} bb ? '
            f'pot {win.get("hand_max_pot", 0):.2f}'
        )
        img = f'<img src="{shot}" alt="{html.escape(cap)}">' if shot else ""
        blocks.append(f'<figure>{img}<figcaption>{html.escape(cap)}</figcaption></figure>')
    return '<div class="gallery">' + "".join(blocks) + "</div>"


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


def main() -> int:
    if not DATA.is_file():
        print(f"missing {DATA} ? run: python tools\\strategy_profitability.py --update-canvas")
        return 1
    data = json.loads(DATA.read_text(encoding="utf-8"))
    days = list(reversed(data.get("daily") or []))
    wins = data.get("daily_top_wins") or {}
    total = sum(d.get("profit_bb", 0.0) for d in days)
    total_usd = sum(d.get("profit_usd", 0.0) for d in days)
    links = " ".join(
        f'<a href="#{html.escape(d["date"])}">{html.escape(d["date"][5:])}</a>' for d in days
    )
    body = "".join(day_block(d, wins.get(d["date"], [])) for d in days)
    page = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>RebetKiller P&L</title>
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
.gallery{{display:flex;flex-wrap:wrap;gap:10px;margin-top:10px}}
figure{{margin:0;width:320px}} img{{width:320px;border-radius:8px;display:block}}
figcaption{{color:#8b95a3;font-size:12px;padding-top:4px}}
nav a{{color:#8b95a3;margin-right:10px;font-size:12px}}
.empty{{color:#8b95a3}}
</style></head><body>
<h1>RebetKiller P&L</h1>
<p class="stats">all-time <span class="{'pos' if total >= 0 else 'neg'}">{total:+.1f} bb</span>
 ? ${total_usd:.2f} ? {len(days)} days ? updated {html.escape(str(data.get('dashboard_updated_at')))}</p>
<nav>{links}</nav>
{body}
</body></html>"""
    OUT.write_text(page, encoding="utf-8")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
