import time
from unittest.mock import MagicMock, patch

from src.actuation.top_up import (
    SHORT_TABLE_REJOIN_COOLDOWN_S,
    TopUpConfig,
    TopUpRunner,
    format_dollars,
    infer_table_buy_in_from_stacks,
    needs_top_up,
    table_has_min_players,
    top_up_status_line,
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


def test_header_shows_max_buy_in_and_top_up_in_dollars():
    assert format_dollars(50) == "$50"
    assert format_dollars(22.5) == "$22.50"
    assert (
        top_up_status_line(
            buy_in=50.0,
            threshold=0.8,
            min_players=4,
        )
        == "max buy-in $50 · top-up < $40 (80%) · leave ≤ 4"
    )
    assert (
        top_up_status_line(
            buy_in=25.0,
            threshold=0.9,
            min_players=4,
        )
        == "max buy-in $25 · top-up < $22.50 (90%) · leave ≤ 4"
    )


def test_learned_buy_in_log_uses_dollars_and_live_header(capsys):
    runner = TopUpRunner(
        TopUpConfig(buy_in_chips=0.0, threshold=0.8, min_players_at_table=4)
    )
    runner.remember_table_buy_in(50.0)
    runner._log_learned_buy_in_once(None, quiet=False)
    out = capsys.readouterr().out
    assert "★ Table buy-in $50 — rebuy when stack < $40 (80% of max)" in out
    assert "max buy-in $50 · top-up < $40 (80%) · leave ≤ 4" in out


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
    runner = TopUpRunner(TopUpConfig(buy_in_chips=0.0, threshold=0.8))
    runner.remember_table_buy_in(50.0)
    runner.reset()
    assert runner.table_buy_in() == 50.0
    assert runner.min_stack() == 40.0


def test_post_reseat_cooldown_blocks_top_up_idle():
    runner = TopUpRunner(TopUpConfig(enabled=True, buy_in_chips=0.0, threshold=0.9))
    runner.remember_table_buy_in(25.0)
    runner._cooldown_until = time.monotonic() + 60.0
    reader = MagicMock()
    snap = _snap(stack=22.0)
    with patch("src.actuation.top_up.leave_seat_visible", return_value=True):
        blocked = runner.tick(reader, snap, dry_run=True)
    assert blocked is False


def test_needs_top_up_uses_learned_buy_in():
    runner = TopUpRunner(TopUpConfig(buy_in_chips=0.0, threshold=0.9))
    runner.remember_table_buy_in(25.0)
    snap = _snap(stack=22.0)
    assert needs_top_up(snap, runner.cfg, buy_in_chips=runner.table_buy_in())
    snap.seats["3"].stack = 23.0
    assert not needs_top_up(snap, runner.cfg, buy_in_chips=runner.table_buy_in())


def test_needs_top_up_below_threshold():
    cfg = TopUpConfig(buy_in_chips=100.0, threshold=0.8)
    assert needs_top_up(_snap(stack=79.0), cfg)
    assert not needs_top_up(_snap(stack=80.0), cfg)


def test_needs_top_up_80_max_table():
    cfg = TopUpConfig(buy_in_chips=80.0, threshold=0.9)
    assert needs_top_up(_snap(stack=71.9), cfg)
    assert not needs_top_up(_snap(stack=72.0), cfg)
    assert not needs_top_up(_snap(stack=79.0), cfg)
    assert not needs_top_up(_snap(stack=79.5), cfg)
    assert not needs_top_up(_snap(stack=80.0), cfg)


def test_80_max_near_full_stack_does_not_leave():
    runner = TopUpRunner(
        TopUpConfig(enabled=True, buy_in_chips=80.0, threshold=0.9)
    )
    runner.remember_table_buy_in(80.0)
    reader = MagicMock()
    snap = _snap(stack=79.5, hero_folded=True, hero_to_act=False)
    with patch("src.actuation.top_up.leave_seat_visible", return_value=True), patch(
        "src.actuation.top_up.take_seat_visible", return_value=False
    ), patch(
        "src.actuation.top_up.read_intended_stack_max_buy_in", return_value=None
    ):
        blocked = runner.tick(reader, snap, dry_run=True)
    assert blocked is False
    assert runner.phase == "idle"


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


def test_stacked_boot_reseats():
    runner = TopUpRunner(
        TopUpConfig(enabled=True, buy_in_chips=25.0, threshold=0.8)
    )
    runner.remember_table_buy_in(25.0)
    reader = MagicMock()
    seated = _snap(stack=0.0)
    with patch("src.actuation.top_up.leave_seat_visible", return_value=False):
        runner.tick(reader, seated, dry_run=True)
    assert runner._hero_was_seated is True

    unseated = _snap(stack=None)
    with patch("src.actuation.top_up.take_seat_visible", return_value=False), patch(
        "src.actuation.top_up.leave_seat_visible", return_value=False
    ):
        blocked = runner.tick(reader, unseated, dry_run=True)
    assert blocked is True
    assert runner.phase == "pick_seat"
    assert runner._reseat_after_bust is True


def test_table_has_min_players_seated():
    snap = _snap(stack=100.0)
    snap.occupied_seat_count = 4
    assert not table_has_min_players(snap, 4, hero_seated=True)
    snap.occupied_seat_count = 5
    assert table_has_min_players(snap, 4, hero_seated=True)


def test_table_has_min_players_unseated():
    snap = _snap(stack=None)
    snap.occupied_seat_count = 3
    assert not table_has_min_players(snap, 4, hero_seated=False)
    snap.occupied_seat_count = 4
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


def test_short_table_plays_one_more_hand_before_leaving():
    from dataclasses import replace

    runner = TopUpRunner(
        TopUpConfig(enabled=True, buy_in_chips=100.0, min_players_at_table=4)
    )
    reader = MagicMock()
    idle = HandSnapshot(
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
    dealt = replace(idle, hero_hole_cards=["Ah", "Kd"])
    with patch("src.actuation.top_up.leave_seat_visible", return_value=True):
        # First sighting arms the grace window and keeps playing.
        assert runner.tick(reader, idle, dry_run=True) is False
        assert runner.phase == "idle"
        # A hand is dealt: still play on.
        assert runner.tick(reader, dealt, dry_run=True) is False
        assert runner.phase == "idle"
        # That hand is over: now leave.
        assert runner.tick(reader, idle, dry_run=True) is True
    assert runner.phase == "leave"


def test_short_table_exit_retries_a_missing_button():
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
            "3": SeatSnapshot(anchor="3", occupied=True, stack=100.0, is_hero=True),
        },
    )
    runner.phase = "exit_game"
    runner.started_at = 100.0
    runner.step_at = 98.0
    failing = MagicMock(ok=False, reason="missing")
    with patch("src.actuation.top_up.click_exit_game", return_value=failing), patch(
        "src.actuation.top_up.time.monotonic", return_value=100.0
    ):
        assert runner.tick(reader, snap, dry_run=False) is True
    # A missing button is a retry, not a completed exit.
    assert runner.phase == "exit_game"
    assert runner._exit_tries == 1


def test_short_table_waits_for_hand_end_after_fold():
    runner = TopUpRunner(
        TopUpConfig(enabled=True, buy_in_chips=100.0, min_players_at_table=4)
    )
    reader = MagicMock()
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=6.0,
        hero_to_act=False,
        action_labels=[],
        check_call_mode=None,
        hero_hole_cards=["7h", "2c"],
        hero_folded=True,
        board_cards=["Ah", "Kd", "9c"],
        occupied_seat_count=3,
        seats={
            "3": SeatSnapshot(
                anchor="3",
                occupied=True,
                stack=98.0,
                is_hero=True,
                folded=True,
            ),
        },
    )
    with patch("src.actuation.top_up.leave_seat_visible", return_value=True):
        blocked = runner.tick(reader, snap, dry_run=True)
    assert blocked is False
    assert runner.phase == "idle"


def test_short_table_leave_then_exits_game():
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
    with patch("src.actuation.top_up.leave_seat_visible", return_value=False), patch(
        "src.actuation.top_up._hero_seated", return_value=False
    ):
        runner.tick(reader, snap, dry_run=True)
    assert runner.phase == "wait_exit"
    assert runner._manual_leave_no_reseat is True
    with patch("src.actuation.top_up.take_seat_visible", return_value=True):
        blocked = runner.tick(reader, snap, dry_run=True)
    assert blocked is True
    assert runner.phase == "wait_exit"
    runner._exit_wait_until = time.monotonic() - 0.1
    runner.tick(reader, snap, dry_run=True)
    assert runner.phase == "exit_game"
    with patch("src.actuation.top_up.exit_game_visible", return_value=False):
        runner.tick(reader, snap, dry_run=True)
    assert runner.phase == "idle"
    assert runner._manual_leave_no_reseat is True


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
    seated.occupied_seat_count = 5
    with patch("src.actuation.top_up.leave_seat_visible", return_value=True):
        runner.tick(reader, seated, dry_run=True)
    assert runner._hero_was_seated is True

    unseated = _snap(stack=None)
    unseated.occupied_seat_count = 5
    with patch("src.actuation.top_up.take_seat_visible", return_value=True), patch(
        "src.actuation.top_up.leave_seat_visible", return_value=False
    ):
        blocked = runner.tick(reader, unseated, dry_run=True)
    assert blocked is False
    assert runner.phase == "idle"
    assert runner._manual_leave_no_reseat is True


def test_low_stack_waits_until_hand_finishes():
    runner = TopUpRunner(
        TopUpConfig(enabled=True, buy_in_chips=25.0, threshold=0.8)
    )
    runner.remember_table_buy_in(25.0)
    reader = MagicMock()
    snap = _snap(stack=19.44, hero_folded=False, hero_to_act=False)
    snap.hero_hole_cards = ["Ks", "Kd"]
    snap.street = "flop"
    snap.board_card_count = 3
    with patch("src.actuation.top_up.leave_seat_visible", return_value=True), patch(
        "src.actuation.top_up.read_intended_stack_max_buy_in", return_value=None
    ):
        blocked = runner.tick(reader, snap, dry_run=True)
    assert blocked is False
    assert runner.phase == "idle"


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


def test_infer_buy_in_from_seated_100_chip_stacks():
    assert (
        infer_table_buy_in_from_stacks(
            [88.89, 92.63, 28.47, 5.75], fallback=25.0
        )
        == 100.0
    )
    assert infer_table_buy_in_from_stacks([99.0, 88.89], fallback=25.0) == 100.0
    assert infer_table_buy_in_from_stacks([107.52, 88.0], fallback=25.0) == 100.0
    assert infer_table_buy_in_from_stacks([70.86, 92.63], fallback=25.0) == 100.0
    # Short stacks near 25 must not mark a 100-chip table as a 25-chip table.
    assert (
        infer_table_buy_in_from_stacks(
            [88.89, 92.63, 23.59, 28.47], fallback=100.0
        )
        == 100.0
    )
    assert (
        infer_table_buy_in_from_stacks(
            [88.89, 92.63, 23.59, 28.47], fallback=25.0
        )
        == 100.0
    )
    assert infer_table_buy_in_from_stacks([99.0, 182.27], fallback=100.0) == 100.0
    # 100-max winners can sit around 130–150; that is still a 100-chip table.
    assert (
        infer_table_buy_in_from_stacks(
            [132.16, 113.21, 93.75, 81.47], fallback=100.0
        )
        == 100.0
    )
    assert infer_table_buy_in_from_stacks([150.0, 100.0], fallback=100.0) == 100.0
    assert infer_table_buy_in_from_stacks([148.0, 93.75], fallback=100.0) == 100.0


def test_infer_buy_in_keeps_smaller_tables():
    assert infer_table_buy_in_from_stacks([24.0, 18.5], fallback=25.0) == 25.0
    assert infer_table_buy_in_from_stacks([48.0, 31.0], fallback=50.0) == 50.0
    assert infer_table_buy_in_from_stacks([70.0, 48.0], fallback=50.0) == 50.0


def test_infer_buy_in_25_max_winner_near_50():
    # Live 25-max table: several stacks at 25, one winner at 51.
    assert (
        infer_table_buy_in_from_stacks(
            [51.0, 38.95, 24.75, 24.5, 24.25, 23.0, 22.75, 12.78],
            fallback=25.0,
        )
        == 25.0
    )
    assert infer_table_buy_in_from_stacks([51.0, 24.5, 23.0], fallback=25.0) == 25.0


def test_infer_buy_in_80_max_table():
    assert infer_table_buy_in_from_stacks([80.0, 76.5, 42.0], fallback=80.0) == 80.0
    assert infer_table_buy_in_from_stacks([80.0, 95.0], fallback=80.0) == 80.0
    assert (
        infer_table_buy_in_from_stacks(
            [80.0, 79.5, 44.1, 26.92, 20.84], fallback=80.0
        )
        == 80.0
    )
    # A 100-max fallback would treat these 80-chip stacks as a 100-max table.
    assert infer_table_buy_in_from_stacks([80.0, 76.5, 42.0], fallback=100.0) == 100.0


def test_seated_short_stack_learns_100_and_leaves():
    runner = TopUpRunner(
        TopUpConfig(enabled=True, buy_in_chips=0.0, threshold=0.9, min_players_at_table=1)
    )
    reader = MagicMock()
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=0.0,
        hero_to_act=False,
        action_labels=[],
        check_call_mode=None,
        hero_folded=True,
        seats={
            "3": SeatSnapshot(
                anchor="3",
                occupied=True,
                stack=88.89,
                is_hero=True,
                name="Vishy",
            ),
            "5": SeatSnapshot(
                anchor="5",
                occupied=True,
                stack=92.63,
                name="RobJungle2",
            ),
            "7": SeatSnapshot(
                anchor="7",
                occupied=True,
                stack=23.59,
                name="Playboiipj",
            ),
        },
    )
    with patch("src.actuation.top_up.leave_seat_visible", return_value=True), patch(
        "src.actuation.top_up.take_seat_visible", return_value=False
    ), patch(
        "src.actuation.top_up.read_intended_stack_max_buy_in", return_value=None
    ):
        blocked = runner.tick(reader, snap, dry_run=True)
    assert runner.table_buy_in() == 100.0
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


def test_im_back_clicked_when_intending_to_stay():
    runner = TopUpRunner(
        TopUpConfig(enabled=True, buy_in_chips=50.0, min_players_at_table=4)
    )
    reader = MagicMock()
    snap = _snap(stack=50.0)
    snap.occupied_seat_count = 6
    with patch("src.actuation.top_up.im_back_visible", return_value=True), patch(
        "src.actuation.top_up.click_im_back"
    ) as click_back, patch(
        "src.actuation.top_up.leave_seat_visible", return_value=True
    ), patch(
        "src.actuation.top_up.take_seat_visible", return_value=False
    ):
        click_back.return_value.ok = True
        blocked = runner.tick(reader, snap, dry_run=True)
    assert blocked is True
    click_back.assert_called_once()
    assert runner.phase == "idle"


def test_im_back_not_clicked_during_short_table_leave():
    runner = TopUpRunner(
        TopUpConfig(enabled=True, buy_in_chips=50.0, min_players_at_table=4)
    )
    runner.phase = "leave"
    runner._leave_for_short_table = True
    runner.started_at = time.monotonic()
    reader = MagicMock()
    snap = _snap(stack=50.0)
    snap.occupied_seat_count = 3
    with patch("src.actuation.top_up.im_back_visible", return_value=True), patch(
        "src.actuation.top_up.click_im_back"
    ) as click_back, patch(
        "src.actuation.top_up.leave_seat_visible", return_value=True
    ), patch(
        "src.actuation.top_up.click_leave_seat"
    ) as click_leave:
        click_leave.return_value.ok = True
        blocked = runner.tick(reader, snap, dry_run=True)
    assert blocked is True
    click_back.assert_not_called()
    click_leave.assert_called_once()


def test_im_back_not_clicked_after_manual_leave():
    runner = TopUpRunner(TopUpConfig(enabled=True, buy_in_chips=50.0))
    runner._manual_leave_no_reseat = True
    reader = MagicMock()
    snap = _snap(stack=None)
    with patch("src.actuation.top_up.im_back_visible", return_value=True), patch(
        "src.actuation.top_up.click_im_back"
    ) as click_back, patch(
        "src.actuation.top_up.leave_seat_visible", return_value=False
    ), patch(
        "src.actuation.top_up.take_seat_visible", return_value=False
    ):
        blocked = runner.tick(reader, snap, dry_run=True)
    click_back.assert_not_called()
    assert blocked is False
    assert runner.phase == "idle"


def test_sitting_out_does_not_look_like_short_table():
    runner = TopUpRunner(
        TopUpConfig(enabled=True, buy_in_chips=50.0, min_players_at_table=4)
    )
    reader = MagicMock()
    snap = _snap(stack=None)
    snap.seats["3"] = SeatSnapshot(
        anchor="3",
        occupied=False,
        stack=None,
        is_hero=True,
        away=True,
        name="Tester",
    )
    snap.occupied_seat_count = 4
    with patch("src.actuation.top_up.im_back_visible", return_value=True), patch(
        "src.actuation.top_up.click_im_back"
    ) as click_back, patch(
        "src.actuation.top_up.leave_seat_visible", return_value=True
    ), patch(
        "src.actuation.top_up.take_seat_visible", return_value=False
    ):
        click_back.return_value.ok = True
        blocked = runner.tick(reader, snap, dry_run=True)
    assert blocked is True
    click_back.assert_called_once()
    assert runner.phase == "idle"


def test_config_outranks_learned_and_store():
    runner = TopUpRunner(TopUpConfig(buy_in_chips=80.0, threshold=0.9))
    runner.remember_table_buy_in(150.0)
    assert runner.table_buy_in() == 80.0
