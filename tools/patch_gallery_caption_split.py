"""Separate the plain caption (viewer) from the marked-up one (tile)."""

from pathlib import Path

p = Path("tools/dashboard.py")
s = p.read_text(encoding="utf-8")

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
'''
s = s[:start] + new_gallery + s[end:]
p.write_text(s, encoding="utf-8", newline="")
print("patched gallery captions")

q = Path("tests/test_gallery_review.py")
t = q.read_text(encoding="utf-8")

old = '''def test_rank_follows_order():
    out = gallery([WIN, dict(WIN, hand_number=4, profit_bb=74.0)])
    assert "#1" in out and "#2" in out
    assert out.index("#1") < out.index("hand 23")
'''
assert t.count(old) == 1, f"rank test anchor {t.count(old)}"
new = '''def test_rank_follows_order():
    out = gallery([WIN, dict(WIN, hand_number=4, profit_bb=74.0)])
    assert out.index("#1") < out.index("#2")
    assert out.index('data-cap="hand 23') < out.index('data-cap="hand 4')


def test_viewer_caption_has_no_markup():
    # data-cap is read with textContent, so it must not carry tags.
    out = gallery([WIN])
    cap = out.split('data-cap="')[1].split(\'"\')[0]
    assert "<span" not in cap
    assert "&lt;span" not in cap
'''
t = t.replace(old, new)
q.write_text(t, encoding="utf-8", newline="")
print("patched rank test")