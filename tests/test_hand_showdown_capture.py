from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot
from src.stats.win_screenshot import (
    ShowdownShotBuffer,
    _looks_like_next_hand_preflop,
    big_win_screenshot_fallback_ready,
    big_win_screenshot_frame_ready,
    dashboard_showdown_capture_ready,
    hand_reached_showdown,
    observer_showdown_capture_ready,
    opponent_hole_cards_visible,
    rebet_hand_settled,
    rebet_payout_frame_ready,
    river_showdown_both_hands_visible,
    showdown_frame_ready,
    showdown_should_reveal_opponent_cards,
    table_at_showdown,
    table_showdown_frame_ready,
)


def _snap(**kwargs) -> HandSnapshot:
    base = dict(
        street="river",
        board_card_count=5,
        pot=20.0,
        hero_to_act=False,
        action_labels=[],
        check_call_mode=None,
        hero_folded=False,
        board_cards=["Ah", "Kd", "Qc", "Js", "9h"],
        hero_hole_cards=["Ac", "As"],
    )
    base.update(kwargs)
    return HandSnapshot(**base)


def test_showdown_villain_cards():
    assert hand_reached_showdown(
        _snap(opponent_hole_cards=["Kh", "Kc"])
    )


def test_showdown_river_hero_still_in():
    assert hand_reached_showdown(_snap())


def test_not_showdown_folded():
    assert not hand_reached_showdown(_snap(hero_folded=True))


def test_rebet_payout_without_both_hands_not_capture_ready():
    snap = _snap(
        hero_folded=True,
        hero_hole_cards=[],
        street="river",
        board_card_count=5,
        board_cards=["Qc", "2d", "7h", "9h", "3s"],
        pot_displayed=0.0,
        showdown_payout_visible=True,
        showdown_pot_award=42.43,
        opponent_hole_cards=["Kh", "Kc"],
    )
    assert rebet_hand_settled(snap)
    assert rebet_payout_frame_ready(snap)
    assert not river_showdown_both_hands_visible(snap)
    assert not dashboard_showdown_capture_ready(snap)
    assert not hand_reached_showdown(snap)


def test_dashboard_showdown_both_hands_on_river():
    snap = _snap(
        opponent_hole_cards=["Kh", "Kc"],
        seats={
            "2": SeatSnapshot(
                anchor="2",
                occupied=True,
                hole_cards=["Ac", "As"],
                is_hero=True,
            ),
            "4": SeatSnapshot(
                anchor="4", occupied=True, hole_cards=["Kh", "Kc"]
            ),
        },
    )
    assert river_showdown_both_hands_visible(snap)
    assert dashboard_showdown_capture_ready(snap)


def test_payout_visible_with_center_pot_still_counts():
    snap = _snap(
        street="river",
        board_card_count=5,
        board_cards=["Qc", "2d", "7h", "9h", "3s"],
        pot_displayed=11.21,
        showdown_payout_visible=True,
        showdown_pot_award=11.21,
    )
    assert rebet_payout_frame_ready(snap)


def test_turn_with_cards_visible_not_settled_without_payout():
    snap = _snap(
        street="turn",
        board_card_count=4,
        board_cards=["Qc", "2d", "7h", "9h"],
        opponent_hole_cards=["Kh", "Kc"],
    )
    assert not rebet_hand_settled(snap)
    assert not table_showdown_frame_ready(snap)


def test_all_in_flop_cards_visible_not_showdown():
    """Flop all-in runout shows both hands; river must complete first."""
    snap = _snap(
        street="flop",
        board_card_count=3,
        board_cards=["9h", "4c", "Ks"],
        opponent_hole_cards=["Kh", "Jd"],
        hero_hole_cards=["As", "Ac"],
    )
    assert not hand_reached_showdown(snap)
    assert not showdown_frame_ready(snap)


def test_turn_four_board_cards_not_showdown():
    snap = _snap(
        street="turn",
        board_card_count=4,
        board_cards=["10s", "Jc", "9d", "Qc"],
        hero_hole_cards=["Qh", "Kd"],
        action_labels=["FOLD", "CHECK"],
    )
    assert not hand_reached_showdown(snap)
    assert not showdown_frame_ready(snap)


def test_river_hero_check_option_not_capture_ready():
    """Board complete, hero still holding check/fold - not the showdown frame."""
    seats = {
        "2": SeatSnapshot(
            anchor="2", occupied=True, hole_cards=["Ac", "As"], is_hero=True
        ),
        "4": SeatSnapshot(anchor="4", occupied=True, hole_cards=["Kh", "Kc"]),
    }
    live = _snap(
        opponent_hole_cards=["Kh", "Kc"],
        seats=seats,
        hero_to_act=True,
        action_labels=["CHECK", "FOLD"],
        check_call_mode="check",
    )
    assert river_showdown_both_hands_visible(live)
    assert not dashboard_showdown_capture_ready(live)
    assert not showdown_frame_ready(live)
    assert not table_showdown_frame_ready(live)
    assert not observer_showdown_capture_ready(live)

    settled = _snap(
        opponent_hole_cards=["Kh", "Kc"],
        seats=seats,
        hero_to_act=False,
        action_labels=["CHECK", "FOLD"],
        check_call_mode="check",
    )
    assert dashboard_showdown_capture_ready(settled)
    assert showdown_frame_ready(settled)


def test_river_facing_call_not_showdown_frame():
    snap = _snap(
        street="river",
        board_card_count=5,
        board_cards=["10s", "Jc", "9d", "Qc", "9h"],
        hero_hole_cards=["Qh", "Kd"],
        hero_to_act=True,
        action_labels=["FOLD", "CALL"],
        to_call=6.7,
    )
    assert hand_reached_showdown(snap)
    assert not showdown_frame_ready(snap)


def test_board_count_mismatch_not_dealt():
    snap = _snap(
        street="river",
        board_card_count=5,
        board_cards=["10s", "Jc", "9d", "Qc"],
        hero_hole_cards=["Qh", "Kd"],
    )
    assert not hand_reached_showdown(snap)


def test_frame_ready_villain_cards():
    assert showdown_frame_ready(_snap(opponent_hole_cards=["Kh", "Kc"]))


def test_frame_ready_full_board():
    assert showdown_frame_ready(_snap(board_cards=["Ah"] * 5))


def test_observer_showdown_ok_when_hero_folded():
    snap = _snap(
        hero_folded=True,
        hero_hole_cards=[],
        opponent_hole_cards=["Kh", "Kc"],
        seats={
            "2": SeatSnapshot(anchor="2", occupied=True, is_hero=True),
            "4": SeatSnapshot(
                anchor="4", occupied=True, hole_cards=["Kh", "Kc"]
            ),
            "5": SeatSnapshot(
                anchor="5", occupied=True, hole_cards=["Qd", "Qs"]
            ),
        },
        showdown_payout_visible=True,
        showdown_pot_award=12.0,
    )
    assert observer_showdown_capture_ready(snap)
    assert not hand_reached_showdown(snap)


def test_payout_with_facedown_river_not_big_win_frame():
    snap = _snap(
        street="river",
        board_card_count=4,
        board_cards=["8s", "Ah", "9c", "3h"],
        hero_hole_cards=["8d", "Qd"],
        showdown_payout_visible=True,
        showdown_pot_award=43.99,
        pot_displayed=43.99,
    )
    assert rebet_payout_frame_ready(snap)
    assert not big_win_screenshot_frame_ready(snap)
    assert not big_win_screenshot_fallback_ready(snap)


def _showdown_seats(*, villain_cards=None, villain_folded=False):
    return {
        "7": SeatSnapshot(
            anchor="7",
            occupied=True,
            hole_cards=["Qc", "Ac"],
            is_hero=True,
            name="hero",
        ),
        "8": SeatSnapshot(
            anchor="8",
            occupied=True,
            folded=villain_folded,
            hole_cards=list(villain_cards or []),
            name="villain",
        ),
    }


def test_payout_facedown_opponent_cards_not_preferred_big_win_frame():
    snap = _snap(
        showdown_payout_visible=True,
        showdown_pot_award=55.82,
        pot_displayed=13.0,
        seats=_showdown_seats(),
    )
    assert showdown_should_reveal_opponent_cards(snap)
    assert not opponent_hole_cards_visible(snap)
    assert big_win_screenshot_fallback_ready(snap)
    assert not big_win_screenshot_frame_ready(snap)


def test_payout_with_opponent_cards_is_preferred_big_win_frame():
    snap = _snap(
        opponent_hole_cards=["8s", "8d"],
        showdown_payout_visible=True,
        showdown_pot_award=55.82,
        seats=_showdown_seats(villain_cards=["8s", "8d"]),
    )
    assert opponent_hole_cards_visible(snap)
    assert big_win_screenshot_frame_ready(snap)


def test_fold_win_payout_without_opponent_cards_is_ready():
    snap = _snap(
        showdown_payout_visible=True,
        showdown_pot_award=12.0,
        seats=_showdown_seats(villain_folded=True),
    )
    assert not showdown_should_reveal_opponent_cards(snap)
    assert big_win_screenshot_frame_ready(snap)


def test_fresh_preflop_deal_not_big_win_frame():
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=0.75,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "CALL"],
        check_call_mode="check",
        hero_hole_cards=["4d", "Js"],
        board_cards=[],
        seats={
            "2": SeatSnapshot(anchor="2", occupied=True, is_hero=True, stack=53.68),
        },
    )
    assert _looks_like_next_hand_preflop(snap)
    assert not big_win_screenshot_frame_ready(snap)


def test_showdown_buffer_pending_for_hand():
    buf = ShowdownShotBuffer()
    buf.hand_number = 4
    buf.relative_path = "runs/hand_shots/x.png"
    buf.showdown_test_frame = True
    assert buf.pending_for_hand(4, showdown_test_only=True) == "runs/hand_shots/x.png"
    assert buf.take_for_hand(4, showdown_test_only=True) == "runs/hand_shots/x.png"
    assert buf.pending_for_hand(4) is None

    buf.hand_number = 6
    buf.relative_path = "runs/hand_shots/y.png"
    buf.showdown_test_frame = False
    assert buf.pending_for_hand(6) == "runs/hand_shots/y.png"
    assert buf.pending_for_hand(6, showdown_test_only=True) is None