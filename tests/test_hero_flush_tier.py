from src.poker.hand_eval import hero_flush_blocker_tier


def test_flush_tier_ace_from_hole_not_board():
    """Board may have higher hearts; tier uses only hole ranks in flush suit."""
    assert (
        hero_flush_blocker_tier(
            hole_cards=["Ah", "5c"],
            board_cards=["Kh", "9h", "2h", "3h", "4c"],
        )
        == "ace"
    )


def test_flush_tier_king_when_board_has_ace():
    assert (
        hero_flush_blocker_tier(
            hole_cards=["Kh", "Qh"],
            board_cards=["Ah", "9h", "5h", "2h", "3c"],
        )
        == "king"
    )


def test_flush_tier_low_when_no_ace_or_king_in_hand():
    assert (
        hero_flush_blocker_tier(
            hole_cards=["Qh", "Jh"],
            board_cards=["Ah", "Kh", "9h", "5h", "2c"],
        )
        == "low"
    )


def test_flush_tier_none_without_made_flush():
    assert (
        hero_flush_blocker_tier(
            hole_cards=["As", "Kc"],
            board_cards=["Ah", "Kh", "9h", "5h", "2c"],
        )
        == "none"
    )