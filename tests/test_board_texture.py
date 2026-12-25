from src.poker.board_texture import (
    board_double_paired,
    four_to_straight_flush,
)


def test_four_to_straight_flush_open_ended():
    assert four_to_straight_flush(["9h", "Th", "Jh", "Qh"])


def test_board_double_paired():
    assert board_double_paired(["Ks", "Kd", "7h", "7c", "2d"])