import time
from unittest.mock import MagicMock, patch

from src.actuation.top_up import (
    TopUpConfig,
    TopUpRunner,
    needs_top_up,
    table_has_min_players,
)
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def _snap(*, stack: float | None, hero_folded: bool = True, hero_to_act: bool = False) -> HandSnapshot:
    seats = {}
    if stack is not None:
        seats["3"] = SeatSnapshot(
            anchor="3",
            occupied=True,
            stack=stack,
            is_hero=True,
            name="Tester",
        )
    return HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=0.0,
        hero_to_act=hero_to_act,
        action_labels=[],
        check_call_mode=None,
        hero_folded=hero_folded,
        seats=seats,
    )


def test_needs_top_up_below_threshold():
    cfg = TopUpConfig(buy_in_chips=100.0, threshold=0.8)
    assert needs_top_up(_snap(stack=79.99), cfg)
    assert not needs_top_up(_snap(stack=80.0), cfg)


def test_needs_top_up_no_stack():
    cfg = TopUpConfig()
    assert not needs_top_up(_snap(stack=None), cfg)


def test_needs_top_up_stripped_display_name():
    """DOM strips '(You)' from seat name; is_hero must still count stack."""
    cfg = TopUpConfig(buy_in_chips=50.0, threshold=0.8)
    snap = _snap(stack=34.0)
    snap.seats["3"].name = "cornwall"
    assert needs_top_up(snap, cfg)


def test_needs_top_up_uses_table_max_override():
    cfg = TopUpConfig(buy_in_chips=50.0, threshold=0.8)
    assert needs_top_up(_snap(stack=79.0), cfg, buy_in_chips=100.0)
    assert not needs_top_up(_snap(stack=80.0), cfg, buy_in_chips=100.0)


def test_idle_unseated_does_not_reseat_by_default():
    runner = TopUpRunner(TopUpConfig(enabled=True, buy_in_chips=100.0))
    reader = MagicMock()
    snap = _snap(stack=None)
    with patch("src.actuation.top_up.take_seat_visible", return_value=False), patch(
        "src.actuation.top_up.leave_seat_visible", return_value=False
    ):
        blocked = runner.tick(reader, snap, dry_run=True)
    assert blocked is False
    assert runner.phase == "idle"


def test_table_has_min_players_seated():
    snap = _snap(stack=100.0)
    snap.occupied_seat_count = 3
    assert not table_has_min_players(snap, 4, hero_seated=True)
    snap.occupied_seat_count = 4
    assert table_has_min_players(snap, 4, hero_seated=True)


def test_table_has_min_players_unseated():
    snap = _snap(stack=None)
    snap.occupied_seat_count = 2
    assert not table_has_min_players(snap, 4, hero_seated=False)
    snap.occupied_seat_count = 3
    assert table_has_min_players(snap, 4, hero_seated=False)


def test_pick_seat_does_not_click_when_already_seated():
    runner = TopUpRunner(
        TopUpConfig(enabled=True, buy_in_chips=100.0, min_players_at_table=4)
    )
    runner.phase = "pick_seat"
    runner._reseat_flow = True
    runner.started_at = time.monotonic()
    reader = MagicMock()
    snap = _snap(stack=100.0)
    snap.occupied_seat_count = 4
    with patch("src.actuation.top_up.leave_seat_visible", return_value=True), patch(
        "src.actuation.top_up.take_seat_visible", return_value=False
    ), patch("src.actuation.top_up.click_empty_seat") as click_empty:
        blocked = runner.tick(reader, snap, dry_run=True)
    assert blocked is True
    assert runner.phase == "wait_seated"
    click_empty.assert_not_called()


def test_idle_unseated_reseats_when_config_enabled():
    runner = TopUpRunner(
        TopUpConfig(
            enabled=True, buy_in_chips=100.0, auto_reseat_when_unseated=True
        )
    )
    reader = MagicMock()
    snap = _snap(stack=None)
    with patch("src.actuation.top_up.take_seat_visible", return_value=False), patch(
        "src.actuation.top_up.leave_seat_visible", return_value=False
    ):
        blocked = runner.tick(reader, snap, dry_run=True)
    assert blocked is True
    assert runner.phase == "pick_seat"