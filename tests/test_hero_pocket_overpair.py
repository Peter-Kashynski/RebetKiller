from src.poker.hand_eval import hero_pocket_overpair, has_set_on_board


def test_hero_pocket_overpair_88_on_low_board():
    assert hero_pocket_overpair(hole_cards=["8h", "8c"], board_cards=["7d", "5s", "2c"])


def test_not_overpair_when_set():
    assert has_set_on_board(hole_cards=["7h", "7c"], board_cards=["7d", "5s", "2c"])
    assert not hero_pocket_overpair(hole_cards=["7h", "7c"], board_cards=["7d", "5s", "2c"])


def test_not_overpair_when_board_overcard():
    assert not hero_pocket_overpair(
        hole_cards=["8h", "8c"], board_cards=["7d", "5s", "2c", "Kh"]
    )