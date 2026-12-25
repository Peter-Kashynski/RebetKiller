from src.decision.pairs_ak_strategy import speculative_spec_draw_call_ok
from src.poker.hand_eval import (
    gutshot_straight_draw_outs,
    speculative_combo_draw_outs,
)
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def test_wheel_gutshot_ad4d_on_3h_10s_5d():
    hole = ["Ad", "4d"]
    board = ["3h", "10s", "5d"]
    assert gutshot_straight_draw_outs(hole_cards=hole, board_cards=board) == 4
    assert speculative_combo_draw_outs(hole_cards=hole, board_cards=board) == 4


def test_ad4d_gutshot_has_implied_odds_vs_pot_bet():
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=2.5,
        hero_to_act=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        to_call=2.5,
        board_cards=["3h", "10s", "5d"],
        hero_hole_cards=["Ad", "4d"],
        seats={
            "v1": SeatSnapshot(
                anchor="v1",
                occupied=True,
                stack=50.0,
                is_hero=False,
            ),
            "hero": SeatSnapshot(
                anchor="hero",
                occupied=True,
                stack=47.0,
                is_hero=True,
            ),
        },
        occupied_seat_count=2,
    )
    assert speculative_spec_draw_call_ok(snap)