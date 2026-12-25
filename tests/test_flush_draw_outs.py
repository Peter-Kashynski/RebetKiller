from src.poker.hand_eval import (
    _double_pair_flush_out_discount,
    flush_draw_outs,
)


def test_flush_outs_unchanged_when_pairing_board_ok():
    assert (
        flush_draw_outs(
            hole_cards=["9h", "8h"],
            board_cards=["Ah", "Kh", "2c"],
        )
        == 9
    )


def test_flush_outs_discount_when_out_double_pairs():
    board = ["Ah", "Ks", "7h", "7c"]
    discount = _double_pair_flush_out_discount(
        board_cards=board,
        suit="h",
        hole_cards=["9h", "8h"],
    )
    assert discount == 1
    assert (
        flush_draw_outs(
            hole_cards=["9h", "8h"],
            board_cards=["Ah", "Ks", "7h", "7c"],
        )
        == 9 - discount
    )