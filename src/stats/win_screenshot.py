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
BIG_WIN_SCREENSHOT_SETTLE_S = 1.6
# Rank labels often appear before hole cards flip. Wait, then keep a fallback.
BIG_WIN_OPPONENT_CARD_WAIT_S = 6.0
# Hole cards reach the DOM before they flip on screen. A cards-only frame is
# only worth taking once they have had this long to turn over.
BIG_WIN_CARD_FLIP_SETTLE_S = 0.7
BIG_WIN_BOARD_POLL_ATTEMPTS = 10
BIG_WIN_BOARD_POLL_INTERVAL_S = 0.15
BIG_WIN_CARD_POLL_ATTEMPTS = 40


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
    """Live action pending - a bet or raise to face, or the hero still to act — not the settled showdown frame."""
    if snap.hero_to_act:
        return True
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


def opponent_hole_cards_visible(snap: HandSnapshot) -> bool:
    """At least one opponent has both hole cards face-up."""
    if len(snap.opponent_hole_cards) >= 2:
        return True
    return any(
        (not seat.is_hero) and len(seat.hole_cards) >= 2
        for seat in snap.seats.values()
    )


def showdown_should_reveal_opponent_cards(snap: HandSnapshot) -> bool:
    """Completed board with an opponent still in — cards should flip."""
    if snap.hero_folded or not _board_fully_dealt(snap):
        return False
    if not snap.seats:
        return True
    live_opponents = [
        seat
        for seat in snap.seats.values()
        if seat.occupied and not seat.is_hero and not seat.folded and not seat.away
    ]
    return len(live_opponents) >= 1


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


def observer_showdown_capture_ready(snap: HandSnapshot) -> bool:
    """Showdown frame even if hero folded: full board, cards or payout visible."""
    if not _board_fully_dealt(snap):
        return False
    if _betting_still_active(snap):
        return False
    if dashboard_showdown_capture_ready(snap):
        return True
    if rebet_payout_frame_ready(snap):
        return True
    return _seats_showing_hole_cards(snap) >= 2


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


def _looks_like_next_hand_preflop(snap: HandSnapshot) -> bool:
    """Cleared board + new deal — not the settled pot we want in the gallery."""
    if rebet_hand_settled(snap):
        return False
    if snap.board_card_count >= 3 or len(snap.board_cards) >= 3:
        return False
    return snap.street == "preflop"


def big_win_screenshot_fallback_ready(snap: HandSnapshot) -> bool:
    """Showdown / payout frame even if opponent cards are still face-down."""
    if _looks_like_next_hand_preflop(snap):
        return False
    if not _board_fully_dealt(snap):
        return False
    if rebet_payout_frame_ready(snap):
        return True
    if dashboard_showdown_capture_ready(snap):
        return True
    return hand_reached_showdown(snap) and table_showdown_frame_ready(snap)


def big_win_screenshot_frame_ready(snap: HandSnapshot) -> bool:
    """Preferred gallery frame: opponent cards up, or a fold-win payout."""
    if not big_win_screenshot_fallback_ready(snap):
        return False
    if opponent_hole_cards_visible(snap):
        return True
    if showdown_should_reveal_opponent_cards(snap):
        return False
    return True


def _cards_have_flipped(cards_seen_at: float | None) -> bool:
    if cards_seen_at is None:
        return False
    return time.monotonic() - cards_seen_at >= BIG_WIN_CARD_FLIP_SETTLE_S


def _wait_for_card_flip(cards_seen_at: float | None) -> None:
    if cards_seen_at is None:
        return
    remaining = BIG_WIN_CARD_FLIP_SETTLE_S - (time.monotonic() - cards_seen_at)
    if remaining > 0:
        time.sleep(remaining)


def _buffer_frame_score(snap: HandSnapshot) -> int:
    cards = opponent_hole_cards_visible(snap)
    payout = rebet_payout_frame_ready(snap)
    if cards and payout:
        return 5
    if cards and (
        dashboard_showdown_capture_ready(snap)
        or (hand_reached_showdown(snap) and showdown_frame_ready(snap))
    ):
        return 4
    if payout:
        return 3
    if dashboard_showdown_capture_ready(snap):
        return 2
    if hand_reached_showdown(snap) and showdown_frame_ready(snap):
        return 1
    return 0


@dataclass
class ShowdownShotBuffer:
    hand_number: int | None = None
    relative_path: str | None = None
    showdown_test_frame: bool = False
    frame_score: int = 0
    ready_since: float | None = None
    cards_since: float | None = None

    def clear(self) -> None:
        self.hand_number = None
        self.relative_path = None
        self.showdown_test_frame = False
        self.frame_score = 0
        self.ready_since = None
        self.cards_since = None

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
    """Best showdown / payout frame this hand — used at hand_end (before UI clears)."""
    if hand_number <= 0:
        return
    if _looks_like_next_hand_preflop(snap) and not rebet_payout_frame_ready(snap):
        return
    test_ready = (
        observer_showdown_capture_ready(snap)
        if observer_showdown
        else dashboard_showdown_capture_ready(snap)
    )
    if observer_showdown:
        score = 2 if test_ready else 0
        if test_ready and opponent_hole_cards_visible(snap):
            score = 4
        test_frame = test_ready
    else:
        test_frame = test_ready
        score = _buffer_frame_score(snap)
    if score <= 0:
        return
    if buf.hand_number != hand_number:
        buf.clear()
        buf.hand_number = hand_number
    if buf.ready_since is None:
        buf.ready_since = time.monotonic()
    elapsed = time.monotonic() - buf.ready_since
    # ReBet often shows WINNER while the river is still face-down.
    if elapsed < BIG_WIN_SCREENSHOT_SETTLE_S:
        return
    if not _board_fully_dealt(snap):
        return
    cards_visible = opponent_hole_cards_visible(snap)
    expect_cards = observer_showdown or showdown_should_reveal_opponent_cards(snap)
    if (
        expect_cards
        and not cards_visible
        and elapsed < BIG_WIN_SCREENSHOT_SETTLE_S + BIG_WIN_OPPONENT_CARD_WAIT_S
    ):
        return
    if cards_visible and buf.cards_since is None:
        buf.cards_since = time.monotonic()
    # Payout overlay is settled; a cards-only frame is still mid-flip.
    if (
        not rebet_payout_frame_ready(snap)
        and buf.cards_since is not None
        and not _cards_have_flipped(buf.cards_since)
    ):
        return
    if score <= buf.frame_score:
        return
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    path = capture_win_screenshot(
        reader,
        log_path=log_path,
        hand_number=hand_number,
        ts=ts,
        delay_s=0,
    )
    if path:
        buf.hand_number = hand_number
        buf.relative_path = path
        buf.showdown_test_frame = test_frame
        buf.frame_score = score


def _safe_slug(text: str) -> str:
    return re.sub(r"[^\w.\-]+", "_", text)[:80]


def capture_big_win_screenshot(
    reader: RebetDomReader,
    *,
    log_path: Path | None,
    hand_number: int | None,
    ts: str,
) -> str | None:
    """Wait for opponent cards to flip, then capture. Skip if the next deal is out."""
    from src.dom.snapshot_from_dom import snapshot_from_dom

    if BIG_WIN_SCREENSHOT_SETTLE_S > 0:
        time.sleep(BIG_WIN_SCREENSHOT_SETTLE_S)
    fallback_ready = False
    cards_seen_at: float | None = None
    polls = BIG_WIN_BOARD_POLL_ATTEMPTS + BIG_WIN_CARD_POLL_ATTEMPTS
    for _ in range(polls):
        dom = reader.read()
        if dom:
            snap = snapshot_from_dom(dom)
            if _looks_like_next_hand_preflop(snap):
                break
            if opponent_hole_cards_visible(snap) and cards_seen_at is None:
                cards_seen_at = time.monotonic()
            if big_win_screenshot_frame_ready(snap):
                # The payout overlay is the settled frame; cards-only needs the flip.
                if rebet_payout_frame_ready(snap) or _cards_have_flipped(cards_seen_at):
                    return capture_win_screenshot(
                        reader,
                        log_path=log_path,
                        hand_number=hand_number,
                        ts=ts,
                        delay_s=0,
                    )
            if big_win_screenshot_fallback_ready(snap):
                fallback_ready = True
        if BIG_WIN_BOARD_POLL_INTERVAL_S > 0:
            time.sleep(BIG_WIN_BOARD_POLL_INTERVAL_S)
    if not fallback_ready:
        return None
    _wait_for_card_flip(cards_seen_at)
    dom = reader.read()
    if not dom:
        return None
    snap = snapshot_from_dom(dom)
    if _looks_like_next_hand_preflop(snap):
        return None
    if not big_win_screenshot_fallback_ready(snap):
        return None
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