"""Wait one more hand before leaving a short table; retry a missing exit button."""
from __future__ import annotations

import py_compile
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOP_UP = ROOT / "src" / "actuation" / "top_up.py"

CHANGES: list[str] = []
MISSES: list[str] = []


def swap(text: str, old: str, new: str, label: str) -> str:
    if old not in text:
        MISSES.append(label)
        return text
    CHANGES.append(label)
    return text.replace(old, new, 1)


def main() -> None:
    t = TOP_UP.read_text(encoding="utf-8")

    t = swap(
        t,
        "SHORT_TABLE_EXIT_WAIT_S = 10.0",
        "SHORT_TABLE_EXIT_WAIT_S = 10.0\n"
        "# Play one more hand after the table goes short before leaving.\n"
        "SHORT_TABLE_ONE_MORE_HAND_MAX_S = 90.0\n"
        "# Exit Game is often missing for a beat after LEAVE SEAT: retry, do not assume success.\n"
        "EXIT_RETRY_GAP_S = 1.5\n"
        "EXIT_MAX_TRIES = 8",
        "constants added",
    )

    t = swap(
        t,
        "    _manual_leave_no_reseat: bool = field(default=False, repr=False)",
        "    _manual_leave_no_reseat: bool = field(default=False, repr=False)\n"
        "    _short_leave_pending: bool = field(default=False, repr=False)\n"
        "    _short_leave_saw_hand: bool = field(default=False, repr=False)\n"
        "    _short_leave_armed_at: float = field(default=0.0, repr=False)\n"
        "    _exit_tries: int = field(default=0, repr=False)",
        "fields added",
    )

    t = swap(
        t,
        "        self._im_back_clicked_at = 0.0\n        self._logged_im_back = False",
        "        self._im_back_clicked_at = 0.0\n"
        "        self._logged_im_back = False\n"
        "        self._short_leave_pending = False\n"
        "        self._short_leave_saw_hand = False\n"
        "        self._short_leave_armed_at = 0.0\n"
        "        self._exit_tries = 0",
        "reset clears the grace state",
    )

    # Clear the grace window if the table fills back up.
    t = swap(
        t,
        "            block_auto_reseat = self._manual_leave_no_reseat",
        "            block_auto_reseat = self._manual_leave_no_reseat\n"
        "            if (\n"
        "                self._short_leave_pending\n"
        "                and min_p > 0\n"
        "                and hero_seated\n"
        "                and table_has_min_players(\n"
        "                    snap, min_p, hero_seated=True, occupied_count=occupied_n\n"
        "                )\n"
        "            ):\n"
        "                self._short_leave_pending = False\n"
        "                self._short_leave_saw_hand = False",
        "grace cleared when the table refills",
    )

    # Grace period before the leave.
    t = swap(
        t,
        """                if _table_hand_in_progress(snap):
                    return False
                if leave_seat_visible(reader):
                    self._arm(snap, "leave", now)
                    self._leave_for_short_table = True
                    n = _occupied_seat_count(snap)
                    _log(
                        f"★ Short table: {n} seated (leave at {min_p} or fewer) — leaving",
                        quiet=log_quiet,
                    )
                    return True
                return True""",
        """                if _table_hand_in_progress(snap):
                    self._short_leave_saw_hand = True
                    return False
                if not self._short_leave_pending:
                    self._short_leave_pending = True
                    self._short_leave_saw_hand = False
                    self._short_leave_armed_at = now
                    n = _occupied_seat_count(snap)
                    _log(
                        f"★ Short table: {n} seated (leave at {min_p} or fewer) — "
                        f"one more hand, then leaving",
                        quiet=log_quiet,
                    )
                    return False
                if (
                    not self._short_leave_saw_hand
                    and now - self._short_leave_armed_at
                    < SHORT_TABLE_ONE_MORE_HAND_MAX_S
                ):
                    return False
                if leave_seat_visible(reader):
                    self._arm(snap, "leave", now)
                    self._leave_for_short_table = True
                    n = _occupied_seat_count(snap)
                    _log(
                        f"★ Short table: {n} seated (leave at {min_p} or fewer) — leaving",
                        quiet=log_quiet,
                    )
                    return True
                return True""",
        "one-hand grace before leaving",
    )

    t = swap(
        t,
        "            self._clicked_exit = False\n            _log(\n                \"★ Short table: waited 10s — exiting table\",",
        "            self._clicked_exit = False\n"
        "            self._exit_tries = 0\n"
        "            _log(\n                \"★ Short table: waited 10s — exiting table\",",
        "exit tries reset on entering exit_game",
    )

    # Retry the exit click instead of declaring success on a missing button.
    t = swap(
        t,
        """        if self.phase == "exit_game":
            if not self._clicked_exit:
                res = click_exit_game(reader, dry_run=dry_run)
                self._clicked_exit = True
                self.step_at = now
                if not res.ok:
                    _log(f"★ Short table: exit failed ({res.reason})", quiet=log_quiet)
            click_leave_game_confirm(reader, dry_run=dry_run)
            if dry_run or not exit_game_visible(reader):
                self.reset()
                self._manual_leave_no_reseat = True
                _log("★ Short table: exited table", quiet=log_quiet)
            return True""",
        """        if self.phase == "exit_game":
            if dry_run:
                self.reset()
                self._manual_leave_no_reseat = True
                _log("★ Short table: exited table (dry run)", quiet=log_quiet)
                return True
            if now - self.step_at >= EXIT_RETRY_GAP_S:
                if self._exit_tries >= EXIT_MAX_TRIES:
                    self.reset()
                    self._manual_leave_no_reseat = True
                    _log(
                        f"★ Short table: exit gave up after {EXIT_MAX_TRIES} tries — "
                        f"seat is left, staying off this table",
                        quiet=log_quiet,
                    )
                    return True
                res = click_exit_game(reader, dry_run=dry_run)
                self.step_at = now
                self._exit_tries += 1
                if res.ok:
                    click_leave_game_confirm(reader, dry_run=dry_run)
                    self.reset()
                    self._manual_leave_no_reseat = True
                    _log("★ Short table: exited table", quiet=log_quiet)
                else:
                    _log(
                        f"★ Short table: exit failed ({res.reason}) — retry "
                        f"{self._exit_tries}/{EXIT_MAX_TRIES}",
                        quiet=log_quiet,
                    )
            return True""",
        "exit click retries",
    )

    tmp = TOP_UP.parent / "top_up.tmpcheck.py"
    tmp.write_text(t, encoding="utf-8")
    try:
        py_compile.compile(str(tmp), doraise=True)
    except py_compile.PyCompileError as exc:
        tmp.unlink()
        raise SystemExit(f"compile failed:\n{exc}")
    tmp.unlink()
    TOP_UP.write_text(t, encoding="utf-8")

    print("\n".join(f"  ok  {c}" for c in CHANGES) or "  (no changes)")
    for miss in MISSES:
        print(f"  ??  {miss}")

    print("\n--- short-table tests ---")
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_top_up.py", "-q", "--no-header",
         "-p", "no:cacheprovider", "-k", "short or leave or exit or min_players"],
        cwd=ROOT,
    )
    raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
