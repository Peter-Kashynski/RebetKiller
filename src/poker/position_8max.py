"""8-max table positions (no 9-max UTG — first seat uses UTG+1 chart)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot

Position8 = Literal["UTG", "UTG1", "LJ", "HJ", "CO", "BTN", "SB", "BB"]

# Clockwise steps after the button (standard 8-handed).
_OFFSET_TO_POSITION: dict[int, Position8] = {
    0: "BTN",
    1: "SB",
    2: "BB",
    3: "UTG",
    4: "UTG1",
    5: "LJ",
    6: "HJ",
    7: "CO",
}

# Map hero 8-max seat → which 9-max RFI row the PDF uses.
CHART_RFI_SOURCE: dict[Position8, str] = {
    "UTG": "UTG+1",
    "UTG1": "UTG+2",
    "LJ": "LJ",
    "HJ": "HJ",
    "CO": "CO",
    "BTN": "BTN",
    "SB": "SB",
    "BB": "BB",
}

# Facing-raise charts key openers by 9-max label; 8-max UTG maps to UTG/UTG+1 bucket.
OpenerChartBucket = Literal[
    "UTG_UTG1",
    "UTG2",
    "LJ",
    "HJ",
    "CO",
    "BTN",
    "SB",
]

OPENER_TO_CHART_BUCKET: dict[Position8, OpenerChartBucket] = {
    "UTG": "UTG_UTG1",
    "UTG1": "UTG2",
    "LJ": "LJ",
    "HJ": "HJ",
    "CO": "CO",
    "BTN": "BTN",
    "SB": "SB",
}


@dataclass(frozen=True)
class TableLayout8:
    """Fixed seat numbering as in ReBet DOM anchors 1–8."""

    button_anchor: int
    seat_anchors_clockwise: tuple[int, ...] = (1, 2, 3, 4, 5, 6, 7, 8)

    def position_for_anchor(self, anchor: int) -> Position8 | None:
        seats = self.seat_anchors_clockwise
        if anchor not in seats or self.button_anchor not in seats:
            return None
        bi = seats.index(self.button_anchor)
        ai = seats.index(anchor)
        offset = (ai - bi) % len(seats)
        return _OFFSET_TO_POSITION.get(offset)


def _anchor_int(anchor: str | None) -> int | None:
    if anchor is None:
        return None
    try:
        return int(anchor)
    except ValueError:
        return None


def hero_anchor(snapshot: HandSnapshot) -> int | None:
    for seat in snapshot.seats.values():
        if seat.is_hero:
            return _anchor_int(seat.anchor)
    return None


def layout_from_snapshot(
    snapshot: HandSnapshot,
    *,
    button_anchor: int | None,
) -> TableLayout8 | None:
    if button_anchor is None:
        return None
    return TableLayout8(button_anchor=button_anchor)


def hero_position_8max(
    snapshot: HandSnapshot,
    layout: TableLayout8 | None,
) -> Position8 | None:
    ha = hero_anchor(snapshot)
    if ha is None or layout is None:
        return None
    return layout.position_for_anchor(ha)


def infer_button_from_blinds(snapshot: HandSnapshot) -> int | None:
    """
    Guess button from blind posts on preflop.
    Returns None if ambiguous.
    """
    seated = [s for s in snapshot.seats.values() if s.occupied and not s.folded]
    posters = [s for s in seated if s.street_bet is not None and s.street_bet > 0]
    if len(posters) < 2:
        # 3-handed: DOM often omits SB post; unposted hero first to act is the button.
        if len(seated) == 3:
            hero_seat = next((s for s in seated if s.is_hero), None)
            if hero_seat and (hero_seat.street_bet or 0) < 0.02:
                btn = _anchor_int(hero_seat.anchor)
                if btn is not None:
                    return btn
        return None
    bets = sorted({round(s.street_bet or 0, 2) for s in posters})
    if len(bets) < 2:
        return None
    sb_amt, bb_amt = bets[0], bets[1]
    if bb_amt <= sb_amt:
        return None
    sb_seats = [s for s in posters if abs((s.street_bet or 0) - sb_amt) < 0.02]
    bb_seats = [s for s in posters if abs((s.street_bet or 0) - bb_amt) < 0.02]
    # Limpers sit at the BB amount, so several seats can match bb_amt.
    # A unique SB post is still enough to place the button.
    if len(sb_seats) != 1 or len(bb_seats) < 1:
        return None

    # 3-handed: the seat without a blind post is the button.
    if len(seated) == 3 and len(bb_seats) == 1:
        blind_anchors = {sb_seats[0].anchor, bb_seats[0].anchor}
        for s in seated:
            if s.anchor not in blind_anchors:
                btn = _anchor_int(s.anchor)
                if btn is not None:
                    return btn

    sb_anchor = _anchor_int(sb_seats[0].anchor)
    if sb_anchor is None:
        return None
    seats = TableLayout8(button_anchor=1).seat_anchors_clockwise
    si = seats.index(sb_anchor) if sb_anchor in seats else None
    if si is None:
        return None
    # SB is one seat after BTN clockwise → BTN is one seat before SB.
    btn_i = (si - 1) % len(seats)
    return seats[btn_i]


def count_limpers(snapshot: HandSnapshot, *, bb_size: float) -> int:
    """Voluntary limps to the BB (posted BB is not a limp)."""
    if bb_size <= 0:
        bb_size = 1.0
    if voluntary_raise_present(snapshot, bb_size=bb_size):
        return 0
    at_bb_villains: list[SeatSnapshot] = []
    posted_all: list[float] = []
    for s in snapshot.seats.values():
        if not s.occupied or s.folded:
            continue
        b = s.street_bet or 0.0
        if b > 0:
            posted_all.append(b)
        if s.is_hero:
            continue
        if abs(b - bb_size) <= 0.03:
            at_bb_villains.append(s)
    if not at_bb_villains:
        return 0
    posted_sorted = sorted(set(round(x, 2) for x in posted_all))
    has_sb_bb_blinds = (
        len(posted_sorted) >= 2
        and posted_sorted[0] < bb_size - 0.02
        and any(abs(x - bb_size) <= 0.03 for x in posted_sorted)
    )
    if has_sb_bb_blinds:
        return max(0, len(at_bb_villains) - 1)
    return len(at_bb_villains)


def villain_limped_to_bb(snapshot: HandSnapshot, *, bb_size: float) -> bool:
    """Villain completed to the big blind (no open raise above BB)."""
    return count_limpers(snapshot, bb_size=bb_size) >= 1


def hero_street_bet_amount(snapshot: HandSnapshot) -> float:
    hero_seat = next((s for s in snapshot.seats.values() if s.is_hero), None)
    if hero_seat is not None and hero_seat.street_bet is not None:
        return hero_seat.street_bet
    return snapshot.hero_street_bet or 0.0


def _unraised_sb_bb_ladder_visible(snapshot: HandSnapshot) -> bool:
    posts = [
        round(s.street_bet or 0.0, 2)
        for s in snapshot.seats.values()
        if s.occupied and (s.street_bet or 0.0) > 0.05
    ]
    if len(posts) < 2:
        return False
    uniq = sorted(set(posts))
    sb_amt, bb_amt = uniq[0], uniq[1]
    if abs(bb_amt - sb_amt * 2.0) > 0.05:
        return False
    if max(posts) > bb_amt + 0.05:
        return False
    return posts.count(sb_amt) == 1


def _hero_unacted_bb_from_posts(snapshot: HandSnapshot) -> bool:
    """
    Hero still sits at the BB post while no other live seat is also at that size.
    After a raise, limpers/SB have either matched, folded, or still leave BB behind.
    """
    hb = hero_street_bet_amount(snapshot)
    if hb <= 0.05:
        return False
    live_at_hb = 0
    posted_half = 0
    live_at_double = 0
    live_at_max = 0
    max_live_villain = 0.0
    live_villain_bets: list[float] = []
    for s in snapshot.seats.values():
        if not s.occupied:
            continue
        b = s.street_bet or 0.0
        if abs(b - hb * 0.5) <= 0.03:
            posted_half += 1
        if s.is_hero or s.folded:
            continue
        live_villain_bets.append(b)
        max_live_villain = max(max_live_villain, b)
        if abs(b - hb) <= 0.03:
            live_at_hb += 1
        if abs(b - hb * 2.0) <= 0.05:
            live_at_double += 1
    if live_at_hb > 0:
        return False
    for b in live_villain_bets:
        if abs(b - max_live_villain) <= 0.03:
            live_at_max += 1
        if abs(b - hb * 2.0) <= 0.05 and b + 0.03 < max_live_villain:
            return False
    # Unique SB at half hero's post: hero put in the big blind.
    if posted_half == 1:
        return True
    # SB gone: BB vs a min-open with callers, all sitting at 2× the BB.
    if (
        max_live_villain > hb + 0.03
        and live_at_double >= 2
        and live_at_max == live_at_double
        and hb >= 0.45
    ):
        return True
    return False


def hero_is_big_blind_preflop(
    snapshot: HandSnapshot,
    layout: TableLayout8 | None = None,
) -> bool:
    if snapshot.street != "preflop":
        return bool(snapshot.hero_defended_as_bb)
    if snapshot.hero_defended_as_bb:
        return True
    pos = hero_position_8max(snapshot, layout)
    if pos == "BB":
        return True
    # Trust a non-BB seat label only while the unraised SB/BB ladder is visible.
    if pos is not None and _unraised_sb_bb_ladder_visible(snapshot):
        return False
    if _hero_unacted_bb_from_posts(snapshot):
        return True
    if pos is not None:
        return False
    return hero_position_8max_with_fallback(snapshot, layout) == "BB"


def hero_position_8max_with_fallback(
    snapshot: HandSnapshot,
    layout: TableLayout8 | None,
) -> Position8 | None:
    pos = hero_position_8max(snapshot, layout)
    if pos is not None:
        return pos
    bb_size = infer_bb_size(snapshot)
    hero_seat = next((s for s in snapshot.seats.values() if s.is_hero), None)
    if hero_seat is None or snapshot.street != "preflop":
        return None
    hb = hero_seat.street_bet or 0.0
    # SB limp + BB both show bb in DOM → button inference fails; hero at bb with check = BB.
    if hb >= bb_size - 0.05 and villain_limped_to_bb(snapshot, bb_size=bb_size):
        return "BB"
    # Unique SB post at half BB: hero is the small blind even if limpers match the BB.
    if (
        bb_size > 0.01
        and abs(hb - bb_size * 0.5) <= 0.05
        and _unraised_sb_bb_ladder_visible(snapshot)
    ):
        return "SB"
    return None


def voluntary_raise_present(snapshot: HandSnapshot, *, bb_size: float) -> bool:
    """True when someone has put in more than the big blind (open / 3-bet)."""
    if bb_size <= 0:
        bb_size = 1.0
    threshold = bb_size + 0.02
    for s in snapshot.seats.values():
        if not s.occupied or s.folded:
            continue
        b = s.street_bet or 0.0
        if b > threshold:
            return True
    return False


def likely_raiser_anchor(snapshot: HandSnapshot, *, bb_size: float) -> int | None:
    """Seat with the largest street bet (open / 3bet), excluding blind-only limps."""
    if not voluntary_raise_present(snapshot, bb_size=bb_size):
        return None
    best: SeatSnapshot | None = None
    best_bet = bb_size + 0.02
    for s in snapshot.seats.values():
        if not s.occupied or s.folded or s.is_hero:
            continue
        b = s.street_bet or 0.0
        if b > best_bet + 0.01:
            best_bet = b
            best = s
    if best is None:
        return None
    return _anchor_int(best.anchor)


def preflop_raise_tiers(
    snapshot: HandSnapshot,
    *,
    bb_size: float,
    include_folded: bool = False,
) -> list[float]:
    """Distinct preflop raise sizes above the BB (open, 3bet, 4bet, …)."""
    if bb_size <= 0:
        bb_size = 1.0
    threshold = bb_size + 0.02
    amounts: set[float] = set()
    for s in snapshot.seats.values():
        if not s.occupied:
            continue
        if s.folded and not include_folded:
            continue
        b = s.street_bet or 0.0
        if b > threshold:
            amounts.add(round(b, 2))
    return sorted(amounts)


def hero_opened_preflop(snapshot: HandSnapshot, *, bb_size: float) -> bool:
    threshold = bb_size + 0.02 if bb_size > 0 else 1.02
    hero_seat = next((s for s in snapshot.seats.values() if s.is_hero), None)
    if hero_seat is None:
        return False
    return (hero_seat.street_bet or 0.0) > threshold


def facing_3bet_after_hero_open(snapshot: HandSnapshot, *, bb_size: float) -> bool:
    """Hero raised first; action is back on hero vs a 3bet (not 4bet+)."""
    if preflop_facing_4bet_plus(snapshot, bb_size=bb_size):
        return False
    if not hero_opened_preflop(snapshot, bb_size=bb_size):
        return False
    tiers = preflop_raise_tiers(snapshot, bb_size=bb_size)
    if len(tiers) < 2:
        return False
    hero_seat = next((s for s in snapshot.seats.values() if s.is_hero), None)
    if hero_seat is None:
        return False
    hb = hero_seat.street_bet or 0.0
    villain_max = 0.0
    for s in snapshot.seats.values():
        if not s.occupied or s.folded or s.is_hero:
            continue
        villain_max = max(villain_max, s.street_bet or 0.0)
    return villain_max > hb + 0.02


def preflop_facing_4bet_plus(snapshot: HandSnapshot, *, bb_size: float) -> bool:
    """True when facing a 4bet or higher (not a plain open / single 3bet)."""
    if bb_size <= 0:
        bb_size = 1.0
    if not voluntary_raise_present(snapshot, bb_size=bb_size):
        return False
    tiers_active = preflop_raise_tiers(snapshot, bb_size=bb_size)
    tiers_all = preflop_raise_tiers(snapshot, bb_size=bb_size, include_folded=True)
    if len(tiers_all) >= 3:
        return True
    hero_seat = next((s for s in snapshot.seats.values() if s.is_hero), None)
    if hero_seat is None:
        return False
    hb = hero_seat.street_bet or 0.0
    threshold = bb_size + 0.02
    if hb <= threshold:
        return False
    villain_max = 0.0
    for s in snapshot.seats.values():
        if not s.occupied or s.folded or s.is_hero:
            continue
        villain_max = max(villain_max, s.street_bet or 0.0)
    if villain_max <= hb + 0.02:
        return False
    # Hero open (≤~4bb) vs a lone 3bet only — not 4bet+.
    max_open_post = bb_size * 4.5
    if (
        len(tiers_active) >= 2
        and abs(hb - min(tiers_active)) <= 0.03
        and hb <= max_open_post + 0.05
    ):
        return False
    return True


def preflop_open_bet_size(snapshot: HandSnapshot, *, bb_size: float) -> float | None:
    raiser_anchor = likely_raiser_anchor(snapshot, bb_size=bb_size)
    if raiser_anchor is None:
        return None
    for s in snapshot.seats.values():
        if _anchor_int(s.anchor) == raiser_anchor:
            b = s.street_bet or 0.0
            return b if b > bb_size + 0.02 else None
    return None


def open_has_caller(snapshot: HandSnapshot, *, bb_size: float) -> bool:
    """True when another player (not the opener) has matched the current open size."""
    open_sz = preflop_open_bet_size(snapshot, bb_size=bb_size)
    if open_sz is None:
        return False
    raiser_anchor = likely_raiser_anchor(snapshot, bb_size=bb_size)
    for s in snapshot.seats.values():
        if not s.occupied or s.folded or s.is_hero:
            continue
        if raiser_anchor is not None and _anchor_int(s.anchor) == raiser_anchor:
            continue
        b = s.street_bet or 0.0
        if abs(b - open_sz) <= 0.03:
            return True
    return False


_PLAUSIBLE_BB_SIZES = (
    0.1,
    0.2,
    0.25,
    0.3,
    0.4,
    0.5,
    0.6,
    0.8,
    1.0,
    1.5,
    2.0,
    2.5,
    3.0,
    4.0,
    5.0,
    10.0,
)


def _is_plausible_bb(amount: float) -> bool:
    return any(abs(amount - bb) <= 0.02 for bb in _PLAUSIBLE_BB_SIZES)


def _bb_from_open_vs_3bet_posts(
    snapshot: HandSnapshot, open_or_bb: float, three_bet_or_open: float
) -> float | None:
    """Blinds gone: 2.4 and 20 is open+3bet, not BB+open, when 2.4 is not a real BB."""
    if three_bet_or_open <= open_or_bb + 0.05:
        return None
    hero = next((s for s in snapshot.seats.values() if s.is_hero), None)
    if hero is None:
        return None
    hb = hero.street_bet or 0.0
    if abs(hb - open_or_bb) > 0.03:
        return None
    # 1.5 is a plausible BB, but after our 3bb open it is the open, not the blind.
    if _is_plausible_bb(open_or_bb) and not snapshot.preflop_3bet:
        return None
    for mult in (4.0, 3.0, 3.5, 2.5, 2.0):
        cand = round(open_or_bb / mult, 2)
        if _is_plausible_bb(cand) and cand + 0.05 < open_or_bb:
            return cand
    return None


def infer_bb_size(snapshot: HandSnapshot) -> float:
    from src.state.seat_tracker import infer_preflop_bb

    bets = sorted(
        {
            round(s.street_bet or 0.0, 2)
            for s in snapshot.seats.values()
            if s.occupied and (s.street_bet or 0) > 0.05
        }
    )
    if not bets:
        return 1.0
    # BB still sitting on the blind: that post is the BB, even if SB folded
    # and a 2bb min-open looks like a 0.5/1.0 blind ladder.
    if len(bets) == 1:
        return bets[0]

    # Folded SB/BB chips still in front (e.g. 0.3, 0.6, 2.4, 20) — BB is the blind.
    if len(bets) >= 3 and bets[0] * 2 >= bets[1] - 0.02:
        return bets[1]

    tracked = infer_preflop_bb(snapshot.seats)
    if tracked is not None and tracked + 0.05 < bets[0]:
        # Blind ladder visible (e.g. 2, 6, 10) — smallest post is BB.
        return tracked
    if tracked is not None and len(bets) >= 3:
        return tracked

    a, b = bets[0], bets[1]
    # Open + 3-bet with blinds folded into amounts (e.g. 6 and 10, real BB 2).
    if len(bets) == 2 and a > 2.5 and b / max(a, 0.01) < 2.5:
        for mult in (3.0, 2.5, 3.5, 4.0, 2.0):
            cand = a / mult
            if 0.25 <= cand <= 5.0:
                return cand
    recovered = (
        _bb_from_open_vs_3bet_posts(snapshot, a, b) if len(bets) == 2 else None
    )
    if recovered is not None:
        return recovered
    # Two smallest posts are usually SB+BB (no open yet).
    if b <= a * 2.5 + 0.05:
        return max(a, b)
    # Open/raise present — smallest post is still the big blind.
    return a