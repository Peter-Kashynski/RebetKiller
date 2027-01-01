"""Pure helpers for the one-card nut flush."""

from __future__ import annotations

from src.decision.nut_flush import (
    dirty_outs,
    nut_flush_suit,
    one_card_straight_flush_available,
)


def test_ace_of_suit_is_the_nut_card() -> None:
    assert nut_flush_suit(["Ah", "7c"], ["Kh", "2h", "9h"]) == "h"


def test_king_is_nut_when_ace_is_on_the_board() -> None:
    assert nut_flush_suit(["Kh", "7c"], ["Ah", "2h", "9h"]) == "h"


def test_king_is_not_nut_when_ace_is_still_out() -> None:
    assert nut_flush_suit(["Kh", "7c"], ["Qh", "2h", "9h"]) is None


def test_two_suited_hole_cards_are_not_this_spot() -> None:
    assert nut_flush_suit(["Ah", "Kh"], ["Qh", "2h", "9h"]) is None


def test_four_on_board_is_the_made_flush() -> None:
    assert nut_flush_suit(["Ah", "7c"], ["Kh", "2h", "9h", "4h"]) == "h"


def test_straight_flush_board_detected() -> None:
    assert one_card_straight_flush_available(["5h", "6h", "7h", "8h"], "h") is True
    assert one_card_straight_flush_available(["5h", "6h", "7h", "Kh"], "h") is False


def test_dirty_outs_are_straight_flush_cards() -> None:
    dirty = dirty_outs(["5h", "6h", "7h"], "h")
    assert dirty == {"3h", "4h", "8h", "9h"}
    assert "2h" not in dirty
