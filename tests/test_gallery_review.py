import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.dashboard import gallery

WIN = {
    "hand_number": 23,
    "profit_bb": 50.72,
    "hand_max_pot": 55.2,
    "screenshot_data_url": "data:image/jpeg;base64,AAA",
    "ts": "2026-12-30T18:42:07+00:00",
}


def test_tile_is_clickable_and_ranked():
    out = gallery([WIN])
    assert 'class="tile"' in out
    assert 'data-full="data:image/jpeg;base64,AAA"' in out
    assert "#1" in out
    assert "taken 1:42 PM ET" in out


def test_rank_follows_order():
    out = gallery([WIN, dict(WIN, hand_number=4, profit_bb=74.0)])
    assert out.index("#1") < out.index("#2")
    assert out.index('data-cap="hand 23') < out.index('data-cap="hand 4')


def test_viewer_caption_has_no_markup():
    # data-cap is read with textContent, so it must not carry tags.
    out = gallery([WIN])
    cap = out.split('data-cap="')[1].split('"')[0]
    assert "<span" not in cap
    assert "&lt;span" not in cap


def test_caption_uses_separator_not_entity():
    out = gallery([WIN])
    assert "&amp;middot;" not in out
    assert "\u00b7" in out


def test_empty():
    assert gallery([]) == ""