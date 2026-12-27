from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class SeatSnapshot:
    """One table seat (anchor 1–8). Vacant seats have occupied=False and no stack."""

    anchor: str
    occupied: bool = False
    stack: float | None = None
    pot_award: float | None = None
    street_bet: float | None = None
    folded: bool = False
    checked: bool = False
    hole_cards: list[str] = field(default_factory=list)
    acting: bool = False
    is_hero: bool = False
    name: str | None = None
    away: bool = False
    # ReBet seat chip HUD: wins(hands), e.g. 3(24).
    hands_won: int | None = None
    hands_played: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)