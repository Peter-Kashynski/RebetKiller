from __future__ import annotations

from src.state.seat_state import SeatSnapshot


def infer_preflop_sb(bb: float | None) -> float | None:
    if bb is None or bb < 0.02:
        return None
    sb = bb / 2.0
    return sb if sb >= 0.01 else None


def blind_post_kind(
    *,
    street_bet: float,
    bb: float | None,
    sb: float | None,
) -> str | None:
    if bb is None:
        return None
    if sb is not None and abs(street_bet - sb) < 0.02:
        return "post_sb"
    if abs(street_bet - bb) < 0.02:
        return "post_bb"
    return None