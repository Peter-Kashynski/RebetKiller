from src.poker.board_texture import (
    board_double_paired,
    card_completes_board_one_line,
    four_to_straight_flush,
)
from src.poker.hand_eval import clean_set_mine_outs


def test_four_to_straight_flush_open_ended():
    assert four_to_straight_flush(["9h", "Th", "Jh", "Qh"])


def test_board_double_paired():
    assert board_double_paired(["Ks", "Kd", "7h", "7c", "2d"])


def test_set_card_completing_one_line_is_not_a_clean_out():
    straight_board = ["6s", "7d", "8c", "9h"]
    assert card_completes_board_one_line("5s", straight_board)
    assert clean_set_mine_outs(
        hole_cards=["5h", "5d"], board_cards=straight_board
    ) == 0

    flush_board = ["Ah", "Kh", "Qh", "Jh"]
    assert card_completes_board_one_line("5h", flush_board)
    assert not card_completes_board_one_line("5s", flush_board)
    assert (
        clean_set_mine_outs(hole_cards=["5c", "5d"], board_cards=flush_board) == 1
    )