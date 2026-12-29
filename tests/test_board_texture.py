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


def test_flop_set_card_making_four_to_straight_is_dirty():
    tjq_board = ["Td", "Js", "Qh"]
    assert card_completes_board_one_line("9c", tjq_board)
    assert clean_set_mine_outs(hole_cards=["9c", "9h"], board_cards=tjq_board) == 0

    jqk_board = ["Jd", "Qs", "Kh"]
    assert card_completes_board_one_line("9c", jqk_board)
    assert clean_set_mine_outs(hole_cards=["9c", "9h"], board_cards=jqk_board) == 0

    low_board = ["5s", "6d", "7c"]
    assert card_completes_board_one_line("8h", low_board)
    assert clean_set_mine_outs(hole_cards=["8h", "8c"], board_cards=low_board) == 0
    assert clean_set_mine_outs(hole_cards=["2c", "2h"], board_cards=low_board) == 2

    dry_board = ["Qd", "5s", "2h"]
    assert not card_completes_board_one_line("9c", dry_board)
    assert clean_set_mine_outs(hole_cards=["9c", "9h"], board_cards=dry_board) == 2