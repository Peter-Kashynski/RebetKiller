"""Wait for hole cards to actually flip before a cards-only gallery frame."""

from pathlib import Path

p = Path("src/stats/win_screenshot.py")
s = p.read_text(encoding="utf-8")

old_const = """# Big-win gallery: let ReBet flip the river / winner UI before CDP capture.
BIG_WIN_SCREENSHOT_SETTLE_S = 1.0
# Rank labels often appear before hole cards flip. Wait, then keep a fallback.
BIG_WIN_OPPONENT_CARD_WAIT_S = 6.0
"""
assert s.count(old_const) == 1, f"const anchor {s.count(old_const)}"
new_const = """# Big-win gallery: let ReBet flip the river / winner UI before CDP capture.
BIG_WIN_SCREENSHOT_SETTLE_S = 1.6
# Rank labels often appear before hole cards flip. Wait, then keep a fallback.
BIG_WIN_OPPONENT_CARD_WAIT_S = 6.0
# Hole cards reach the DOM before they flip on screen. A cards-only frame is
# only worth taking once they have had this long to turn over.
BIG_WIN_CARD_FLIP_SETTLE_S = 0.7
"""
s = s.replace(old_const, new_const)

helper_anchor = "def _buffer_frame_score(snap: HandSnapshot) -> int:\n"
assert s.count(helper_anchor) == 1, f"helper anchor {s.count(helper_anchor)}"
helpers = '''def _cards_have_flipped(cards_seen_at: float | None) -> bool:
    if cards_seen_at is None:
        return False
    return time.monotonic() - cards_seen_at >= BIG_WIN_CARD_FLIP_SETTLE_S


def _wait_for_card_flip(cards_seen_at: float | None) -> None:
    if cards_seen_at is None:
        return
    remaining = BIG_WIN_CARD_FLIP_SETTLE_S - (time.monotonic() - cards_seen_at)
    if remaining > 0:
        time.sleep(remaining)


'''
s = s.replace(helper_anchor, helpers + helper_anchor)

# --- buffer: remember when the cards appeared and hold the shot until they turn ---
old_field = """    frame_score: int = 0
    ready_since: float | None = None
"""
assert s.count(old_field) == 1, f"field anchor {s.count(old_field)}"
s = s.replace(
    old_field,
    """    frame_score: int = 0
    ready_since: float | None = None
    cards_since: float | None = None
""",
)

old_clear = """        self.frame_score = 0
        self.ready_since = None
"""
assert s.count(old_clear) == 1, f"clear anchor {s.count(old_clear)}"
s = s.replace(
    old_clear,
    """        self.frame_score = 0
        self.ready_since = None
        self.cards_since = None
""",
)

old_gate = """    if score <= buf.frame_score:
        return
    ts = time.strftime"""
assert s.count(old_gate) == 1, f"gate anchor {s.count(old_gate)}"
s = s.replace(
    old_gate,
    """    if cards_visible and buf.cards_since is None:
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
    ts = time.strftime""",
)

# --- direct capture: same gate, plus wait before any fallback shot ---
old_loop = """    fallback_ready = False
    polls = BIG_WIN_BOARD_POLL_ATTEMPTS + BIG_WIN_CARD_POLL_ATTEMPTS
    for _ in range(polls):
        dom = reader.read()
        if dom:
            snap = snapshot_from_dom(dom)
            if _looks_like_next_hand_preflop(snap):
                break
            if big_win_screenshot_frame_ready(snap):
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
"""
assert s.count(old_loop) == 1, f"loop anchor {s.count(old_loop)}"
new_loop = """    fallback_ready = False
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
"""
s = s.replace(old_loop, new_loop)

p.write_text(s, encoding="utf-8", newline="")
print("patched src/stats/win_screenshot.py")