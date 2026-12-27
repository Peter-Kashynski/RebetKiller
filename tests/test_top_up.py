import time
from unittest.mock import MagicMock, patch

from src.actuation.top_up import (
    SHORT_TABLE_REJOIN_COOLDOWN_S,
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


def test_buy_in_log_survives_brief_unseated_flicker():
    runner = TopUpRunner(TopUpConfig(buy_in_chips=50.0, threshold=0.9))
    runner.remember_table_buy_in(50.0)
    runner._logged_table_buy_in = True
    reader = MagicMock()
    seated = _snap(stack=50.0)
    unseated = _snap(stack=None)
    with patch("src.actuation.top_up.leave_seat_visible", return_value=True), patch(
        "src.actuation.top_up.take_seat_visible", return_value=False
    ):
        runner.tick(reader, seated, dry_run=True)
    with patch("src.actuation.top_up.leave_seat_visible", return_value=False), patch(
        "src.actuation.top_up.take_seat_visible", return_value=False
    ):
        runner.tick(reader, unseated, dry_run=True)
    assert runner._logged_table_buy_in is True
    assert runner.table_buy_in() == 50.0


def test_learned_table_buy_in_survives_reset():
    runner = TopUpRunner(TopUpConfig(buy_in_chips=100.0, threshold=0.8))
    runner.remember_table_buy_in(50.0)
    runner.reset()
    assert runner.table_buy_in() == 50.0
    assert runner.min_stack() == 40.0


def test_post_reseat_cooldown_blocks_top_up_idle():
    runner = TopUpRunner(TopUpConfig(enabled=True, buy_in_chips=25.0, threshold=0.9))
    runner.remember_table_buy_in(25.0)
    runner._cooldown_until = time.monotonic() + 60.0
    reader = MagicMock()
    snap = _snap(stack=22.0)
    with patch("src.actuation.top_up.leave_seat_visible", return_value=True):
        blocked = runner.tick(reader, snap, dry_run=True)
    assert blocked is False


def test_needs_top_up_uses_learned_buy_in():
    runner = TopUpRunner(TopUpConfig(buy_in_chips=100.0, threshold=0.9))
    runner.remember_table_buy_in(25.0)
    snap = _snap(stack=22.0)
    assert needs_top_up(snap, runner.cfg, buy_in_chips=runner.table_buy_in())
    snap.seats["3"].stack = 23.0
    assert not needs_top_up(snap, runner.cfg, buy_in_chips=runner.table_buy_in())


def test_needs_top_up_below_threshold():
    cfg = TopUpConfig(buy_in_chips=100.0, threshold=0.8)
    assert needs_top_up(_snap(stack=79.0), cfg)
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


def test_short_table_does_not_fold_bb_plays_hand():
    runner = TopUpRunner(
        TopUpConfig(enabled=True, buy_in_chips=100.0, min_players_at_table=4)
    )
    reader = MagicMock()
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=True,
        action_labels=["FOLD", "CALL", "CHECK"],
        check_call_mode="call",
        hero_hole_cards=["7h", "2c"],
        hero_folded=False,
        occupied_seat_count=3,
        seats={
            "3": SeatSnapshot(
                anchor="3",
                occupied=True,
                stack=98.0,
                is_hero=True,
            ),
        },
    )
    with patch("src.actuation.top_up.leave_seat_visible", return_value=True):
        blocked = runner.tick(reader, snap, dry_run=True)
    assert blocked is False
    assert runner.phase == "idle"


def test_short_table_leaves_between_hands_not_mid_deal():
    runner = TopUpRunner(
        TopUpConfig(enabled=True, buy_in_chips=100.0, min_players_at_table=4)
    )
    reader = MagicMock()
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=0.0,
        hero_to_act=False,
        action_labels=[],
        check_call_mode=None,
        hero_hole_cards=[],
        hero_folded=False,
        occupied_seat_count=3,
        seats={
            "3": SeatSnapshot(
                anchor="3",
                occupied=True,
                stack=100.0,
                is_hero=True,
            ),
        },
    )
    with patch("src.actuation.top_up.leave_seat_visible", return_value=True):
        blocked = runner.tick(reader, snap, dry_run=True)
    assert blocked is True
    assert runner.phase == "leave"
    assert runner._leave_for_short_table is True


def test_short_table_leave_sets_rejoin_cooldown():
    runner = TopUpRunner(
        TopUpConfig(enabled=True, buy_in_chips=100.0, min_players_at_table=4)
    )
    runner.phase = "leave"
    runner._clicked_leave = True
    runner._leave_for_short_table = True
    runner.started_at = time.monotonic()
    reader = MagicMock()
    snap = _snap(stack=None)
    snap.occupied_seat_count = 3
    before = time.monotonic()
    with patch("src.actuation.top_up.leave_seat_visible", return_value=False), patch(
        "src.actuation.top_up._hero_seated", return_value=False
    ):
        runner.tick(reader, snap, dry_run=True)
    assert runner.phase == "idle"
    assert runner._cooldown_until >= before + SHORT_TABLE_REJOIN_COOLDOWN_S - 0.5


def test_short_table_cooldown_blocks_pick_seat():
    runner = TopUpRunner(
        TopUpConfig(enabled=True, buy_in_chips=100.0, min_players_at_table=4)
    )
    runner._cooldown_until = time.monotonic() + 60.0
    reader = MagicMock()
    snap = _snap(stack=None)
    snap.occupied_seat_count = 4
    with patch("src.actuation.top_up.take_seat_visible", return_value=True):
        blocked = runner.tick(reader, snap, dry_run=True)
    assert blocked is False
    assert runner.phase == "idle"


def test_manual_leave_above_threshold_blocks_table_fill_reseat():
    runner = TopUpRunner(
        TopUpConfig(enabled=True, buy_in_chips=100.0, min_players_at_table=4)
    )
    runner.remember_table_buy_in(100.0)
    reader = MagicMock()
    seated = _snap(stack=95.0)
    seated.occupied_seat_count = 4
    with patch("src.actuation.top_up.leave_seat_visible", return_value=True):
        runner.tick(reader, seated, dry_run=True)
    assert runner._hero_was_seated is True

    unseated = _snap(stack=None)
    unseated.occupied_seat_count = 4
    with patch("src.actuation.top_up.take_seat_visible", return_value=True), patch(
        "src.actuation.top_up.leave_seat_visible", return_value=False
    ):
        blocked = runner.tick(reader, unseated, dry_run=True)
    assert blocked is False
    assert runner.phase == "idle"
    assert runner._manual_leave_no_reseat is True


def test_low_stack_still_topups_after_seated():
    runner = TopUpRunner(
        TopUpConfig(enabled=True, buy_in_chips=100.0, threshold=0.8)
    )
    runner.remember_table_buy_in(100.0)
    reader = MagicMock()
    snap = _snap(stack=70.0, hero_folded=True, hero_to_act=False)
    with patch("src.actuation.top_up.leave_seat_visible", return_value=True), patch(
        "src.actuation.top_up.read_intended_stack_max_buy_in", return_value=None
    ):
        blocked = runner.tick(reader, snap, dry_run=True)
    assert blocked is True
    assert runner.phase == "leave"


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