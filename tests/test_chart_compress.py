import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.dashboard import IDLE_COST, _compress_units, chart


def test_idle_hours_cost_only_the_cap():
    # 10:00 -> 20:00 is 600 real minutes.
    units, span = _compress_units([600, 1200], 0)
    assert units == [0.0, IDLE_COST]
    assert span == IDLE_COST


def test_short_gaps_keep_real_spacing():
    units, span = _compress_units([600, 610], 0)
    assert units == [0.0, 10.0]
    assert span == 10.0


def test_tail_extends_but_is_capped():
    units, span = _compress_units([600], 400)
    assert units == [0.0]
    assert span == IDLE_COST


def test_idle_gap_capped_against_a_short_gap():
    # 10-minute gap vs 810-minute gap: the long one must cost the cap, not 81x.
    units, _ = _compress_units([10, 20, 830, 840], 0)
    assert units[1] - units[0] == 10.0
    assert units[2] - units[1] == IDLE_COST


def _day(times, values):
    return {
        "cumulative_bb": values,
        "times": times,
        "time_start": times[0],
        "time_end": times[-1],
    }


def _xs(svg):
    points = re.search(r'<polyline points="([^"]+)"', svg).group(1)
    return [float(pair.split(",")[0]) for pair in points.split()]


def test_two_clusters_render_one_gap():
    svg = chart(_day(["00:10", "00:20", "13:40", "13:50"], [0, 5, 40, 44]))
    assert "no timed hands" not in svg
    xs = _xs(svg)
    # Step render pairs points per hand: xs[2] closes cluster 1, xs[3] opens 2.
    gap = xs[3] - xs[2]
    width = xs[-1] - xs[0]
    # 800 of 830 real minutes would be 96% of the axis; capped it must be well under.
    assert gap / width < 0.6


def test_labels_cover_both_clusters():
    svg = chart(_day(["00:10", "00:20", "13:40", "13:50"], [0, 5, 40, 44]))
    assert "00:10" in svg
    assert "13:40" in svg