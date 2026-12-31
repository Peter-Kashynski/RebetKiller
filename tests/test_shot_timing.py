import pytest

from src.stats import win_screenshot as ws
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def _snap(**over):
    base = dict(
        street="river",
        board_card_count=5,
        pot=152.5,
        hero_to_act=False,
        to_call=0.0,
        action_labels=["CHECK"],
        check_call_mode=None,
        hero_hole_cards=["Js", "8s"],
        opponent_hole_cards=["Kd", "Ac"],
        board_cards=["5h", "7c", "4c", "3d", "10c"],
        seats={
            "1": SeatSnapshot(
                anchor="1", occupied=True, stack=18.56, hole_cards=["Kd", "Ac"]
            ),
            "2": SeatSnapshot(
                anchor="2", occupied=True, stack=0.0, is_hero=True,
                hole_cards=["Js", "8s"],
            ),
        },
    )
    base.update(over)
    return HandSnapshot(**base)


class _Clock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


@pytest.fixture
def clock(monkeypatch):
    c = _Clock()
    monkeypatch.setattr(ws.time, "monotonic", c)
    monkeypatch.setattr(ws.time, "sleep", lambda _s: None)
    return c


@pytest.fixture
def shots(monkeypatch):
    taken: list[str] = []

    def fake(reader, **_kw):
        taken.append("shot")
        return "runs/hand_shots/x.png"

    monkeypatch.setattr(ws, "capture_win_screenshot", fake)
    return taken


def test_card_flip_gate_holds_then_releases(clock, shots):
    buf = ws.ShowdownShotBuffer()
    snap = _snap()
    ws.buffer_showdown_screenshot(
        buf, object(), snap, hand_number=4, log_path=None
    )
    clock.t += 1.7  # past the base settle, still inside the flip window
    ws.buffer_showdown_screenshot(
        buf, object(), snap, hand_number=4, log_path=None
    )
    assert shots == []
    clock.t += 0.8  # past settle + flip
    ws.buffer_showdown_screenshot(
        buf, object(), snap, hand_number=4, log_path=None
    )
    assert shots == ["shot"]


def test_payout_overlay_does_not_wait_for_flip(clock, shots):
    buf = ws.ShowdownShotBuffer()
    snap = _snap(showdown_payout_visible=True)
    ws.buffer_showdown_screenshot(
        buf, object(), snap, hand_number=4, log_path=None
    )
    clock.t += 1.7
    ws.buffer_showdown_screenshot(
        buf, object(), snap, hand_number=4, log_path=None
    )
    assert shots == ["shot"]


def test_cards_have_flipped_boundaries(clock):
    assert not ws._cards_have_flipped(None)
    assert not ws._cards_have_flipped(clock.t)
    assert ws._cards_have_flipped(clock.t - ws.BIG_WIN_CARD_FLIP_SETTLE_S - 0.01)