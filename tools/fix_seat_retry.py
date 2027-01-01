"""Seat retry: re-pick a seat when TAKE THE SEAT fails because the seat was sniped."""

from __future__ import annotations

import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

SRC = Path("src/actuation/top_up.py")
src = SRC.read_text(encoding="utf-8")

EDITS = [
    (
        "const",
        '''PICK_SEAT_POLL_S = 0.12
''',
        '''PICK_SEAT_POLL_S = 0.12
# A seat can be sniped between the empty-seat click and TAKE THE SEAT.
TAKE_SEAT_MAX_TRIES = 3
''',
    ),
    (
        "field",
        '''    _exit_tries: int = field(default=0, repr=False)
''',
        '''    _exit_tries: int = field(default=0, repr=False)
    _take_tries: int = field(default=0, repr=False)
''',
    ),
    (
        "reset",
        '''        self._short_leave_armed_at = 0.0
        self._exit_tries = 0
''',
        '''        self._short_leave_armed_at = 0.0
        self._exit_tries = 0
        self._take_tries = 0
''',
    ),
    (
        "arm",
        '''        self._reseat_flow = reseat
        if not reseat:
            self._picked_seat = None
            self._intended_buy_in = None
''',
        '''        self._reseat_flow = reseat
        # Always forget the previous seat attempt so a retry picks a fresh one.
        self._planned_seat = None
        self._logged_seat_pick = None
        self._picked_seat = None
        self._intended_buy_in = None
        self._take_tries = 0
''',
    ),
    (
        "helper",
        '''    def _idle_blocked(self, now: float) -> bool:
''',
        '''    def _reset_seat_choice(self) -> None:
        """Forget the seat we were trying so pick_seat chooses a fresh one."""
        self._planned_seat = None
        self._logged_seat_pick = None
        self._picked_seat = None
        self._clicked_take = False
        self._set_stack_max = False
        self._take_tries = 0

    def _idle_blocked(self, now: float) -> bool:
''',
    ),
    (
        "take-dialog-gone",
        '''            self._sync_buy_in_from_dialog(reader)
            if take_seat_visible(reader):
''',
        '''            self._sync_buy_in_from_dialog(reader)
            dialog_up = take_seat_visible(reader)
            if not dialog_up:
                # Dialog gone and we are not seated: the seat was taken by
                # somebody else. Do not wait for STEP_TIMEOUT_S - re-pick now.
                if now - self.step_at >= POLL_GAP_S:
                    _log(
                        f"★ Top-up: seat {self._picked_seat} taken - picking another",
                        quiet=log_quiet,
                    )
                    self._reset_seat_choice()
                    self.phase = "pick_seat"
                    self.step_at = now
                return True
            if dialog_up:
''',
    ),
    (
        "take-click",
        '''                if not self._clicked_take and now - self.step_at >= POLL_GAP_S:
                    res = click_take_seat(reader, dry_run=dry_run)
                    self._clicked_take = True
                    self.step_at = now
                    if res.ok:
                        self.phase = "wait_seated"
                    else:
                        _log(
                            f"★ Top-up: take seat failed ({res.reason})",
                            quiet=log_quiet,
                        )
''',
        '''                if not self._clicked_take and now - self.step_at >= POLL_GAP_S:
                    if self._take_tries >= TAKE_SEAT_MAX_TRIES:
                        _log(
                            f"★ Top-up: take seat refused {self._take_tries}x - picking another",
                            quiet=log_quiet,
                        )
                        self._reset_seat_choice()
                        self.phase = "pick_seat"
                        self.step_at = now
                        return True
                    res = click_take_seat(reader, dry_run=dry_run)
                    self.step_at = now
                    self._take_tries += 1
                    if res.ok:
                        self._clicked_take = True
                        self.phase = "wait_seated"
                    else:
                        _log(
                            f"★ Top-up: take seat failed ({res.reason})",
                            quiet=log_quiet,
                        )
''',
    ),
    (
        "wait-seated",
        '''        if self.phase == "wait_seated":
            if not _hero_effectively_seated(snap, reader, self.prefer_anchor):
                return True
''',
        '''        if self.phase == "wait_seated":
            if not _hero_effectively_seated(snap, reader, self.prefer_anchor):
                if (
                    now - self.step_at >= POLL_GAP_S
                    and not take_seat_visible(reader)
                    and not leave_seat_visible(reader)
                ):
                    _log(
                        f"★ Top-up: seat {self._picked_seat} not granted - picking another",
                        quiet=log_quiet,
                    )
                    self._reset_seat_choice()
                    self.phase = "pick_seat"
                    self.step_at = now
                return True
''',
    ),
]

for label, old, new in EDITS:
    n = src.count(old)
    if n != 1:
        raise SystemExit(f"{label}: expected 1 match, found {n}")
    src = src.replace(old, new, 1)

backup = SRC.with_suffix(".py.bak")
shutil.copy2(SRC, backup)
SRC.write_text(src, encoding="utf-8")

try:
    py_compile.compile(str(SRC), doraise=True)
except py_compile.PyCompileError as exc:
    shutil.copy2(backup, SRC)
    raise SystemExit(f"compile failed, reverted:\n{exc}")

print("patched: seat retry on sniped seat (take/wait_seated re-pick)")

proc = subprocess.run(
    [sys.executable, "-m", "pytest", "tests/test_top_up.py", "-q"],
    capture_output=True, text=True,
)
print(proc.stdout.strip()[-1500:])
