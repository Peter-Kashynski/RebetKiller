"""Save table screenshots for winning hands (showdown / win overlay)."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from pathlib import Path

from src.config import ROOT
from src.dom.rebet_reader import RebetDomReader
from src.state.hand_state import HandSnapshot

# Early buffer: capture while showdown UI is still up (hand_end is often after board clear).
SHOWDOWN_EARLY_DELAY_S = 0.12
PAYOUT_POLL_ATTEMPTS = 15
PAYOUT_POLL_INTERVAL_S = 0.12
# Fallback if we missed the buffer (hand_end is already late — do not add more wait).
WIN_SCREENSHOT_DELAY_S = 0.0
# Big-win gallery: let ReBet flip the river / winner UI before CDP capture.
BIG_WIN_SCREENSHOT_SETTLE_S = 1.0
BIG_WIN_BOARD_POLL_ATTEMPTS = 10
BIG_WIN_BOARD_POLL_INTERVAL_S = 0.15


def _board_fully_dealt(snap: HandSnapshot) -> bool:
    """All five community cards face-up on the felt (not ReBet's face-down river + SHOW)."""
    cards = snap.board_cards
    if len(cards) < 5:
        return False
    n = snap.board_card_count
    if n < 5:
        return False
    # Trust the parsed card list over street when counts disagree (hidden river slot).
    if len(cards) != n:
        return False
    if snap.street == "river":
        return True
    return n >= 5


def _betting_still_active(snap: HandSnapshot) -> bool:
    """Facing a bet or raise — not the settled showdown frame."""
    labels = {lbl.upper() for lbl in snap.action_labels}
    if labels & {"CALL", "BET", "RAISE"}:
        return True
    if snap.to_call is not None and snap.to_call > 0.05:
        return True
    if snap.opponent_bet is not None and snap.opponent_bet > 0.05:
        return True
    return False


def _showdown_cards_visible(snap: HandSnapshot) -> bool:
    if len(snap.opponent_hole_cards) >= 2:
        return True
    return len(snap.hero_hole_cards) >= 2


def _seats_showing_hole_cards(snap: HandSnapshot) -> int:
    return sum(
        1 for seat in snap.seats.values() if len(seat.hole_cards) >= 2
    )


def river_showdown_both_hands_visible(snap: HandSnapshot) -> bool:
    """River complete with at least two players' hole cards face-up on the table."""
    if not _board_fully_dealt(snap):
        return False
    if _seats_showing_hole_cards(snap) >= 2:
        return True
    return (
        len(snap.hero_hole_cards) >= 2
        and len(snap.opponent_hole_cards) >= 2
    )


def dashboard_showdown_capture_ready(snap: HandSnapshot) -> bool:
    """Screenshot moment: full board, both hands showing, no live bet facing."""
    if not river_showdown_both_hands_visible(snap):
        return False
    if _betting_still_active(snap):
        return False
    return True


def hand_reached_showdown(snap: HandSnapshot) -> bool:
    """Hero did not fold and the hand finished to showdown (river complete).

    All-in on an earlier street exposes hole cards while the board is still
    running out; that is not showdown until the river is dealt.
    """
    if snap.hero_folded or not _board_fully_dealt(snap):
        return False
    return _showdown_cards_visible(snap)


def rebet_hand_settled(snap: HandSnapshot) -> bool:
    """Hand over — winner shows white stack + yellow pot won under their name."""
    return snap.showdown_payout_visible


def rebet_payout_frame_ready(snap: HandSnapshot) -> bool:
    """Yellow pot-under-name overlay; not live betting."""
    if not rebet_hand_settled(snap):
        return False
    if _betting_still_active(snap):
        return False
    if snap.hero_to_act:
        return False
    return True


def wait_for_showdown_capture_frame(
    reader: RebetDomReader,
    *,
    attempts: int = PAYOUT_POLL_ATTEMPTS,
    interval_s: float = PAYOUT_POLL_INTERVAL_S,
) -> HandSnapshot | None:
    """Poll for river + both hole cards visible (briefly after river)."""
    from src.dom.snapshot_from_dom import snapshot_from_dom

    for _ in range(attempts):
        dom = reader.read()
        if dom:
            snap = snapshot_from_dom(dom)
            if dashboard_showdown_capture_ready(snap):
                return snap
        if interval_s > 0:
            time.sleep(interval_s)
    return None


def table_at_showdown(snap: HandSnapshot) -> bool:
    """Settled showdown (ReBet payout overlay, or river with tabled cards)."""
    if rebet_hand_settled(snap):
        return True
    if not _board_fully_dealt(snap):
        return False
    return _showdown_cards_visible(snap)


def showdown_frame_ready(snap: HandSnapshot) -> bool:
    """Table still on post-river showdown UI (not all-in runout or next deal)."""
    if snap.hero_folded or not _board_fully_dealt(snap):
        return False
    if _betting_still_active(snap):
        return False
    return _showdown_cards_visible(snap)


def table_showdown_frame_ready(snap: HandSnapshot) -> bool:
    """Frame to screenshot — payout overlay, or river settled with cards shown."""
    if rebet_hand_settled(snap):
        return True
    if not _board_fully_dealt(snap):
        return False
    if _betting_still_active(snap):
        return False
    return _showdown_cards_visible(snap)


@dataclass
class ShowdownShotBuffer:
    hand_number: int | None = None
    relative_path: str | None = None
    showdown_test_frame: bool = False

    def clear(self) -> None:
        self.hand_number = None
        self.relative_path = None
        self.showdown_test_frame = False

    def pending_for_hand(
        self, hand_number: int | None, *, showdown_test_only: bool = False
    ) -> str | None:
        """Buffered PNG path for this hand, if captured earlier in the hand."""
        if hand_number is None or hand_number != self.hand_number:
            return None
        if showdown_test_only and not self.showdown_test_frame:
            return None
        return self.relative_path

    def take_for_hand(
        self, hand_number: int | None, *, showdown_test_only: bool = False
    ) -> str | None:
        if hand_number is None or hand_number != self.hand_number:
            return None
        if showdown_test_only and not self.showdown_test_frame:
            return None
        path = self.relative_path
        self.clear()
        return path


def buffer_showdown_screenshot(
    buf: ShowdownShotBuffer,
    reader: RebetDomReader,
    snap: HandSnapshot,
    *,
    hand_number: int,
    log_path: Path | None,
    observer_showdown: bool = False,
) -> None:
    """First good showdown frame this hand — saved for hand_end P&L / dashboard."""
    if hand_number <= 0 or buf.hand_number == hand_number:
        return
    test_ready = dashboard_showdown_capture_ready(snap)
    if observer_showdown:
        ready = test_ready
        test_frame = test_ready
    else:
        test_frame = test_ready
        ready = test_ready or (
            rebet_payout_frame_ready(snap)
            and river_showdown_both_hands_visible(snap)
        )
        if not ready:
            ready = hand_reached_showdown(snap) and showdown_frame_ready(snap)
    if not ready:
        return
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    path = capture_win_screenshot(
        reader,
        log_path=log_path,
        hand_number=hand_number,
        ts=ts,
        delay_s=SHOWDOWN_EARLY_DELAY_S,
    )
    if path:
        buf.hand_number = hand_number
        buf.relative_path = path
        buf.showdown_test_frame = test_frame


def _safe_slug(text: str) -> str:
    return re.sub(r"[^\w.\-]+", "_", text)[:80]


def capture_big_win_screenshot(
    reader: RebetDomReader,
    *,
    log_path: Path | None,
    hand_number: int | None,
    ts: str,
) -> str | None:
    """Wait for river face-up, then PNG — not the early showdown buffer."""
    from src.dom.snapshot_from_dom import snapshot_from_dom

    if BIG_WIN_SCREENSHOT_SETTLE_S > 0:
        time.sleep(BIG_WIN_SCREENSHOT_SETTLE_S)
    for _ in range(BIG_WIN_BOARD_POLL_ATTEMPTS):
        dom = reader.read()
        if dom:
            snap = snapshot_from_dom(dom)
            if len(snap.board_cards) >= 5:
                return capture_win_screenshot(
                    reader,
                    log_path=log_path,
                    hand_number=hand_number,
                    ts=ts,
                    delay_s=0,
                )
        if BIG_WIN_BOARD_POLL_INTERVAL_S > 0:
            time.sleep(BIG_WIN_BOARD_POLL_INTERVAL_S)
    return capture_win_screenshot(
        reader,
        log_path=log_path,
        hand_number=hand_number,
        ts=ts,
        delay_s=0,
    )


def capture_win_screenshot(
    reader: RebetDomReader,
    *,
    log_path: Path | None,
    hand_number: int | None,
    ts: str,
    delay_s: float | None = None,
) -> str | None:
    """PNG via CDP; returns project-relative posix path or None on failure."""
    pause = WIN_SCREENSHOT_DELAY_S if delay_s is None else delay_s
    if pause > 0:
        time.sleep(pause)
    png = reader.capture_page_png()
    if not png:
        return None
    stem = log_path.stem if log_path else "session"
    out_dir = ROOT / "runs" / "hand_shots" / _safe_slug(stem)
    out_dir.mkdir(parents=True, exist_ok=True)
    ts_slug = _safe_slug(ts.replace(":", "-"))
    hn = hand_number if hand_number is not None else 0
    path = out_dir / f"hand_{hn}_{ts_slug}.png"
    path.write_bytes(png)
    return path.relative_to(ROOT).as_posix()