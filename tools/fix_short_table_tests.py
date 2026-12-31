"""Cover the one-hand grace and the exit retry."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEST = ROOT / "tests" / "test_top_up.py"

NEW_GRACE = '''def test_short_table_plays_one_more_hand_before_leaving():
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


'''


def main() -> None:
    text = TEST.read_text(encoding="utf-8")
    pattern = re.compile(
        r"\ndef test_short_table_leaves_between_hands_not_mid_deal\(\):.*?(?=\ndef |\Z)",
        re.S,
    )
    match = pattern.search(text)
    if not match:
        raise SystemExit("old grace test not found")
    text = text[: match.start()] + "\n" + NEW_GRACE + text[match.end():].lstrip("\n")
    TEST.write_text(text, encoding="utf-8")
    print("  ok  grace + exit-retry tests written")

    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_top_up.py", "-q", "--no-header",
         "-p", "no:cacheprovider", "-k", "short or leave or exit or min_players"],
        cwd=ROOT,
    )
    raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
