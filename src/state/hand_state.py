from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from src.state.seat_state import SeatSnapshot


@dataclass
class HandSnapshot:
    """Single-frame perception merged with stabilized tracker fields."""

    street: str
    board_card_count: int
    pot: float | None
    hero_to_act: bool
    action_labels: list[str]
    check_call_mode: str | None
    pot_displayed: float | None = None
    to_call: float | None = None
    opponent_bet: float | None = None
    bet_preset_count: int = 0
    bet_presets: list[str] = field(default_factory=list)
    bet_preset_amounts: list[float | None] = field(default_factory=list)
    hero_street_bet: float | None = None
    pot_raw: float | None = None
    hero_folded: bool = False
    opponent_folded: bool = False
    hero_checked: bool = False
    opponent_checked: bool = False
    # Sticky: hero checked this street, even if the CHECK badge later disappears.
    hero_checked_this_street: bool = False
    board_cards: list[str] = field(default_factory=list)
    hero_hole_cards: list[str] = field(default_factory=list)
    opponent_hole_cards: list[str] = field(default_factory=list)
    seats: dict[str, SeatSnapshot] = field(default_factory=dict)
    occupied_seat_count: int = 0
    acting_seat_anchor: str | None = None
    preflop_raiser_anchor: str | None = None
    # Seat of our team partner this frame; None when not seated.
    partner_anchor: str | None = None
    # True once preflop saw an open and a 3bet (or more).
    preflop_3bet: bool = False
    # "called" | "check_check" | "bet" after flop action
    premium_top_set_flop_line: str | None = None
    # Turn had no street wager before river (check-check through turn).
    turn_street_check_through: bool = False
    # "check" | "called" | "bet_called" | "bet_raised_called" after turn closes.
    hero_turn_wager_line: str | None = None
    hero_bb_limped_pot: bool = False
    hero_saw_flop: bool = False
    # BB this hand — limp pot, call open, or blind defend (not just limped-pot flag).
    hero_defended_as_bb: bool = False
    # ReBet hand-over UI: white stack + yellow pot under winner (global.light).
    showdown_payout_visible: bool = False
    showdown_winner_anchor: str | None = None
    showdown_pot_award: float | None = None
    confidence: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        if self.seats:
            data["seats"] = {k: v.to_dict() for k, v in self.seats.items()}
        return data


@dataclass
class HandLogEvent:
    """Emitted when street or pot changes meaningfully."""

    event: str
    street: str
    board_card_count: int
    pot: float | None
    hero_to_act: bool
    action_labels: list[str]
    board_cards: list[str] = field(default_factory=list)
    hero_hole_cards: list[str] = field(default_factory=list)
    seat_anchor: str | None = None
    seat_name: str | None = None
    seat_stack: float | None = None
    seat_street_bet: float | None = None
    action_kind: str | None = None
    action_line: str | None = None
    hand_number: int | None = None
    # Frozen in _close_hand before tracker reset (main.py hand_pnl).
    pnl_hero_saw_flop: bool | None = None
    pnl_stack_open: float | None = None
    pnl_buy_in_excluded_chips: float | None = None
    pnl_max_pot: float | None = None
    pnl_hero_invested_chips: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            k: v
            for k, v in asdict(self).items()
            if not k.startswith("pnl_") or v is not None
        }