"""Ranked thumbnail grid with a fullscreen reviewer."""

from pathlib import Path

p = Path("tools/dashboard.py")
s = p.read_text(encoding="utf-8")

old_css = """.gallery{{display:flex;flex-wrap:wrap;gap:10px;margin-top:10px}}
figure{{margin:0;width:320px}} img{{width:320px;border-radius:8px;display:block}}
figcaption{{color:#8b95a3;font-size:12px;padding-top:4px}}
"""
assert s.count(old_css) == 1, f"css anchor {s.count(old_css)}"
new_css = """.gallery{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px;margin-top:12px}}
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
"""
s = s.replace(old_css, new_css)

# Replace the whole gallery function by slicing between ASCII markers; the
# body contains a non-ASCII separator, so it cannot be matched verbatim.
start_marker = "def gallery(wins: list[dict]) -> str:\n"
assert s.count(start_marker) == 1, f"gallery start {s.count(start_marker)}"
start = s.index(start_marker)
end_marker = '''    return '<div class="gallery">' + "".join(blocks) + "</div>"
'''
assert s.count(end_marker) == 1, f"gallery end {s.count(end_marker)}"
end = s.index(end_marker) + len(end_marker)

new_gallery = r'''def gallery(wins: list[dict]) -> str:
    if not wins:
        return ""
    blocks = []
    for rank, win in enumerate(wins, start=1):
        shot = win.get("screenshot_data_url") or ""
        parts = [f'hand {win.get("hand_number")}']
        parts.append(f'<span class="bb">{win.get("profit_bb", 0):+.1f} bb</span>')
        parts.append(f'pot {win.get("hand_max_pot", 0):.2f}')
        stamp = _eastern_clock(win.get("ts"))
        if stamp:
            parts.append(f"taken {stamp}")
        cap = " \u00b7 ".join(parts)
        img = (
            f'<img src="{shot}" alt="{html.escape(cap)}" loading="lazy">' if shot else ""
        )
        blocks.append(
            f'<figure class="tile" data-full="{shot}" data-cap="{html.escape(cap)}">'
            f'<span class="rank">#{rank}</span>{img}'
            f'<figcaption class="cap">{cap}</figcaption></figure>'
        )
    return '<div class="gallery">' + "".join(blocks) + "</div>"
'''
s = s[:start] + new_gallery + s[end:]

anchor = "def day_block(day: dict, wins: list[dict]) -> str:\n"
assert s.count(anchor) == 1, f"insert anchor {s.count(anchor)}"
assets = '''def _eastern_clock(ts: str | None) -> str | None:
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


'''
s = s.replace(anchor, assets + anchor)

imp = "from pathlib import Path\n"
assert s.count(imp) == 1, f"import anchor {s.count(imp)}"
s = s.replace(imp, "from datetime import datetime, timedelta, timezone\n" + imp)

old_tail = '{body}\n</body></html>'
assert s.count(old_tail) == 1, f"tail anchor {s.count(old_tail)}"
s = s.replace(
    old_tail,
    '{body}\n{lightbox}\n<script>{lightbox_js}</script>\n</body></html>',
)

old_page = '    page = f"""<!doctype html>'
assert s.count(old_page) == 1, f"page anchor {s.count(old_page)}"
s = s.replace(
    old_page,
    '    lightbox = LIGHTBOX_HTML\n    lightbox_js = LIGHTBOX_JS\n    page = f"""<!doctype html>',
)

p.write_text(s, encoding="utf-8", newline="")
print("patched tools/dashboard.py")