from src.decision.chart_preflop import (
    decide_chart_8max_preflop,
    decide_chart_preflop_check_down,
    is_preflop_spot,
)
from src.decision.action import ActionKind
from src.poker.position_8max import TableLayout8, hero_position_8max, voluntary_raise_present
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def test_position_offset_from_button():
    layout = TableLayout8(button_anchor=2)
    assert layout.position_for_anchor(2) == "BTN"
    assert layout.position_for_anchor(3) == "SB"
    assert layout.position_for_anchor(4) == "BB"
    assert layout.position_for_anchor(5) == "UTG"
    assert layout.position_for_anchor(6) == "UTG1"


def test_8max_utg_uses_wider_chart_rfi():
    seats = {
        str(i): SeatSnapshot(
            anchor=str(i),
            occupied=True,
            stack=100.0,
            street_bet=0.0,
            is_hero=(i == 5),
        )
        for i in range(1, 9)
    }
    seats["3"].street_bet = 0.5
    seats["4"].street_bet = 1.0
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=1.5,
        hero_to_act=True,
        action_labels=["FOLD", "RAISE"],
        check_call_mode=None,
        hero_hole_cards=["Ah", "Kh"],
        seats=seats,
    )
    layout = TableLayout8(button_anchor=2)
    assert hero_position_8max(snap, layout) == "UTG"
    action = decide_chart_8max_preflop(snap)
    assert action.kind.name == "RAISE"
    assert "chart_rfi_UTG" in action.reason


def test_8max_utg_folds_trash():
    seats = {
        str(i): SeatSnapshot(
            anchor=str(i),
            occupied=i <= 6,
            stack=100.0,
            is_hero=(i == 5),
        )
        for i in range(1, 9)
    }
    seats["3"].street_bet = 0.5
    seats["4"].street_bet = 1.0
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=1.5,
        hero_to_act=True,
        action_labels=["FOLD", "RAISE"],
        check_call_mode=None,
        hero_hole_cards=["7h", "2d"],
        seats=seats,
    )
    layout = TableLayout8(button_anchor=2)
    assert hero_position_8max(snap, layout) == "UTG"
    action = decide_chart_8max_preflop(snap)
    assert action.kind.name == "FOLD"


def test_three_handed_button_when_dom_omits_sb_post():
    seats = {
        "1": SeatSnapshot(anchor="1", occupied=True, stack=100.0, street_bet=2.0),
        "2": SeatSnapshot(
            anchor="2",
            occupied=True,
            stack=170.0,
            street_bet=None,
            is_hero=True,
        ),
        "3": SeatSnapshot(anchor="3", occupied=True, stack=101.0, street_bet=None),
    }
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=True,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        to_call=2.0,
        hero_hole_cards=["7d", "7h"],
        seats=seats,
    )
    from src.poker.position_8max import infer_button_from_blinds

    assert infer_button_from_blinds(snap) == 2
    action = decide_chart_8max_preflop(snap)
    assert action.kind.name == "RAISE"
    assert action.reason == "chart_rfi_BTN_77"


def test_three_handed_button_is_seat_without_blinds():
    seats = {
        "1": SeatSnapshot(anchor="1", occupied=True, stack=200.0, street_bet=2.0),
        "2": SeatSnapshot(
            anchor="2",
            occupied=True,
            stack=172.0,
            street_bet=None,
            is_hero=True,
        ),
        "3": SeatSnapshot(anchor="3", occupied=True, stack=99.0, street_bet=1.0),
    }
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=True,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["5c", "Ac"],
        seats=seats,
    )
    from src.poker.position_8max import infer_button_from_blinds

    assert infer_button_from_blinds(snap) == 2
    layout = TableLayout8(button_anchor=2)
    assert hero_position_8max(snap, layout) == "BTN"
    from src.strategy.preflop_8max_ranges import should_rfi

    assert should_rfi("BTN", snap.hero_hole_cards)
    action = decide_chart_8max_preflop(snap)
    assert action.kind.name == "RAISE"
    assert action.reason == "chart_rfi_BTN_A5s"


def test_btn_j9s_raises_unopened():
    seats = {
        "1": SeatSnapshot(anchor="1", occupied=True, stack=200.0, street_bet=2.0),
        "2": SeatSnapshot(
            anchor="2",
            occupied=True,
            stack=172.0,
            street_bet=None,
            is_hero=True,
        ),
        "3": SeatSnapshot(anchor="3", occupied=True, stack=99.0, street_bet=1.0),
    }
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=True,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        to_call=2.0,
        hero_hole_cards=["Js", "9s"],
        seats=seats,
    )
    action = decide_chart_8max_preflop(snap)
    assert action.kind.name == "RAISE"
    assert action.reason == "chart_rfi_BTN_J9s"
    assert action.raise_to_bb == 3.0


def test_btn_82o_folds_unopened():
    seats = {
        "1": SeatSnapshot(anchor="1", occupied=True, stack=200.0, street_bet=2.0),
        "2": SeatSnapshot(
            anchor="2",
            occupied=True,
            stack=172.0,
            street_bet=None,
            is_hero=True,
        ),
        "3": SeatSnapshot(anchor="3", occupied=True, stack=99.0, street_bet=1.0),
    }
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=True,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        to_call=2.0,
        hero_hole_cards=["8c", "2d"],
        seats=seats,
    )
    action = decide_chart_8max_preflop(snap)
    assert action.kind.name == "FOLD"
    assert "82o" in action.reason


def test_btn_qto_opens_when_only_blinds_posted():
    """Repro: CALL 2 with BB=2 and SB=1 is not facing a raise."""
    seats = {
        "1": SeatSnapshot(anchor="1", occupied=True, stack=197.0, street_bet=2.0),
        "2": SeatSnapshot(
            anchor="2",
            occupied=True,
            stack=175.0,
            street_bet=None,
            is_hero=True,
            acting=True,
        ),
        "3": SeatSnapshot(anchor="3", occupied=True, stack=100.0, street_bet=1.0),
    }
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=True,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        to_call=2.0,
        hero_hole_cards=["Qd", "Tc"],
        seats=seats,
    )
    assert not voluntary_raise_present(snap, bb_size=2.0)
    layout = TableLayout8(button_anchor=2)
    assert hero_position_8max(snap, layout) == "BTN"
    action = decide_chart_8max_preflop(snap)
    assert action.kind.name == "RAISE"
    assert action.reason == "chart_rfi_BTN_QTo"


def test_btn_qts_raises_when_dom_says_flop_but_no_board():
    seats = {
        "1": SeatSnapshot(anchor="1", occupied=True, stack=200.0, street_bet=2.0),
        "2": SeatSnapshot(
            anchor="2",
            occupied=True,
            stack=172.0,
            street_bet=None,
            is_hero=True,
        ),
        "3": SeatSnapshot(anchor="3", occupied=True, stack=99.0, street_bet=1.0),
    }
    snap = HandSnapshot(
        street="flop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        to_call=2.0,
        hero_hole_cards=["Qc", "10c"],
        seats=seats,
    )
    assert is_preflop_spot(snap)
    action = decide_chart_8max_preflop(snap)
    assert action.kind == ActionKind.RAISE
    assert action.reason == "chart_rfi_BTN_QTs"


def test_sb_unopened_matches_btn_range():
    seats = {
        "1": SeatSnapshot(anchor="1", occupied=True, stack=392.0, street_bet=2.0),
        "2": SeatSnapshot(
            anchor="2", occupied=True, stack=383.0, street_bet=None, folded=True
        ),
        "3": SeatSnapshot(
            anchor="3",
            occupied=True,
            stack=422.0,
            street_bet=1.0,
            is_hero=True,
        ),
    }
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        to_call=1.0,
        hero_hole_cards=["3h", "3s"],
        seats=seats,
        occupied_seat_count=3,
    )
    layout = TableLayout8(button_anchor=2)
    assert hero_position_8max(snap, layout) == "SB"
    action = decide_chart_8max_preflop(snap)
    assert action.kind == ActionKind.RAISE
    assert action.reason == "chart_rfi_SB_33"


def test_facing_rfi_btn_3bets_tt_vs_co_bucket():
    from src.strategy.preflop_8max_ranges import facing_rfi_action

    assert facing_rfi_action("BTN", "CO", ["Th", "Td"]) == "3bet"
    assert facing_rfi_action("BTN", "CO", ["7h", "2d"]) == "fold"
    assert facing_rfi_action("CO", "HJ", ["9s", "9h"]) == "call"


def test_sb_raises_77_when_btn_folds():
    """BTN folds: SB is raise-or-fold vs BB — 77 is in SB RFI, not chart_sb_fold."""
    seats = {
        "1": SeatSnapshot(anchor="1", occupied=True, stack=392.0, street_bet=2.0),
        "2": SeatSnapshot(
            anchor="2", occupied=True, stack=383.0, street_bet=None, folded=True
        ),
        "3": SeatSnapshot(
            anchor="3",
            occupied=True,
            stack=422.0,
            street_bet=1.0,
            is_hero=True,
        ),
    }
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        to_call=1.0,
        opponent_folded=True,
        hero_hole_cards=["7d", "7h"],
        seats=seats,
        occupied_seat_count=3,
    )
    layout = TableLayout8(button_anchor=2)
    assert hero_position_8max(snap, layout) == "SB"
    action = decide_chart_8max_preflop(snap)
    assert action.kind == ActionKind.RAISE
    assert action.reason == "chart_rfi_SB_77"


def test_bb_iso_ajo_vs_sb_limp():
    """SB limp (both at 2bb in DOM) — AJo is in _BB_VS_SB 3bet bucket."""
    seats = {
        "1": SeatSnapshot(
            anchor="1",
            occupied=True,
            stack=399.0,
            street_bet=None,
            folded=True,
            is_hero=False,
        ),
        "2": SeatSnapshot(anchor="2", occupied=True, stack=396.0, street_bet=2.0),
        "3": SeatSnapshot(
            anchor="3",
            occupied=True,
            stack=395.0,
            street_bet=2.0,
            is_hero=True,
        ),
    }
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=4.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["Js", "Ac"],
        seats=seats,
        occupied_seat_count=3,
    )
    action = decide_chart_8max_preflop(snap)
    assert action.kind == ActionKind.RAISE
    assert action.reason == "chart_bb_iso_sb_AJo"
    assert action.raise_pot_percent == 75
    assert action.raise_to_bb is None


def test_btn_33_is_rfi():
    seats = {
        "1": SeatSnapshot(anchor="1", occupied=True, stack=100.0, street_bet=2.0),
        "3": SeatSnapshot(
            anchor="3",
            occupied=True,
            stack=400.0,
            street_bet=None,
            is_hero=True,
        ),
        "2": SeatSnapshot(anchor="2", occupied=True, stack=397.0, street_bet=1.0),
    }
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        to_call=2.0,
        hero_hole_cards=["3h", "3s"],
        seats=seats,
    )
    action = decide_chart_8max_preflop(snap)
    assert action.kind == ActionKind.RAISE
    assert action.reason == "chart_rfi_BTN_33"


def test_unknown_hole_cards_waits_not_fold():
    snap = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        to_call=2.0,
        hero_hole_cards=[],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=100.0, street_bet=1.0),
            "2": SeatSnapshot(anchor="2", occupied=True, stack=100.0, street_bet=2.0),
            "3": SeatSnapshot(
                anchor="3",
                occupied=True,
                stack=100.0,
                street_bet=None,
                is_hero=True,
            ),
        },
    )
    action = decide_chart_preflop_check_down(snap)
    assert action.kind == ActionKind.NONE
    assert action.reason == "unknown_hole_cards"


def test_chart_preflop_postflop_is_check_down_not_pair():
    snap = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=10.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        hero_hole_cards=["6d", "Qd"],
        board_cards=["6h", "9c", "10h"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=100.0, is_hero=True),
        },
    )
    action = decide_chart_preflop_check_down(snap)
    assert action.kind == ActionKind.CHECK
    assert action.reason == "check_down"
    assert "pair_or_better" not in action.reason