import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.dashboard import _eastern_clock


def test_utc_converts_to_eastern():
    assert _eastern_clock("2026-12-30T18:42:07+00:00") == "1:42 PM ET"


def test_midnight_and_noon_render():
    assert _eastern_clock("2026-12-30T05:05:00+00:00") == "12:05 AM ET"
    assert _eastern_clock("2026-12-30T17:00:00+00:00") == "12:00 PM ET"


def test_naive_stamp_is_treated_as_utc():
    assert _eastern_clock("2026-12-30T18:42:07") == "1:42 PM ET"


def test_missing_or_garbage():
    assert _eastern_clock(None) is None
    assert _eastern_clock("") is None
    assert _eastern_clock("not-a-time") is None