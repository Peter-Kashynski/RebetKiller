from __future__ import annotations

from src.state.hand_state import HandSnapshot


def hero_hole_key(cards: list[str]) -> tuple[str, ...] | None:
    if len(cards) < 2:
        return None
    return tuple(sorted(cards[:2]))


def preflop_pot_reset(
    *,
    board_count: int,
    dom_pot: float | None,
    pot_ledger: float | None,
) -> bool:
    """Site pot often drops to blinds level when a new hand is dealt (board still empty)."""
    if board_count != 0 or dom_pot is None or pot_ledger is None:
        return False
    if dom_pot >= pot_ledger - 0.5:
        return False
    # Won hand / new deal: center pot shrinks (e.g. 36 → 3).
    return dom_pot <= pot_ledger * 0.6 or dom_pot <= pot_ledger - 2.0


def snap_for_hand_flush(
    *,
    street: str,
    board_count: int,
    pot: float | None,
    hero_to_act: bool,
    action_labels: list[str],
    board_cards: list[str],
    hero_hole_cards: list[str],
    raw: HandSnapshot,
) -> HandSnapshot:
    return HandSnapshot(
        street=street,
        board_card_count=board_count,
        pot=pot,
        hero_to_act=hero_to_act,
        action_labels=list(action_labels),
        check_call_mode=raw.check_call_mode,
        pot_displayed=raw.pot_displayed,
        pot_raw=raw.pot,
        to_call=raw.to_call,
        opponent_bet=raw.opponent_bet,
        hero_street_bet=raw.hero_street_bet,
        hero_folded=raw.hero_folded,
        opponent_folded=raw.opponent_folded,
        hero_checked=raw.hero_checked,
        opponent_checked=raw.opponent_checked,
        board_cards=list(board_cards),
        hero_hole_cards=list(hero_hole_cards),
        opponent_hole_cards=list(raw.opponent_hole_cards),
        seats=dict(raw.seats),
        occupied_seat_count=raw.occupied_seat_count,
        acting_seat_anchor=raw.acting_seat_anchor,
        confidence=dict(raw.confidence),
    )