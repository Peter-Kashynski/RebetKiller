from src.decision.action import Action, ActionKind
from src.state.hand_state import HandLogEvent, HandSnapshot
from src.state.seat_state import SeatSnapshot
from src.stats.hand_pnl_console import (
    compact_decision_console_line,
    compact_pnl_hole_cards,
    compact_preflop_fold_console_visible,
    compact_preflop_recap_at_hand_end,
    compact_seat_action_console_line,
    compact_showdown_console_line,
    hand_pnl_console_line,
    hand_pnl_console_visible,
    hand_pnl_skip_top_up_artifact,
    showdown_villain_hands,
)


def test_skip_after_buy_in_excluded_near_zero():
    assert hand_pnl_skip_top_up_artifact(
        saw_flop=False,
        profit_chips=-0.1,
        bb_size=0.5,
        max_pot=0.75,
        buy_in_excluded_chips=2.75,
        hero_invested_chips=0.0,
    )


def test_skip_no_flop_rebuy_bookkeeping_fake_loss():
    assert hand_pnl_skip_top_up_artifact(
        saw_flop=False,
        profit_chips=-3.5,
        bb_size=0.5,
        max_pot=0.75,
        buy_in_excluded_chips=3.0,
        hero_invested_chips=0.25,
    )


def test_do_not_skip_bb_preflop_fold():
    assert not hand_pnl_skip_top_up_artifact(
        saw_flop=False,
        profit_chips=-0.5,
        bb_size=0.5,
        max_pot=1.0,
        buy_in_excluded_chips=0.0,
        hero_invested_chips=0.5,
    )


def test_do_not_skip_flop_hand():
    assert not hand_pnl_skip_top_up_artifact(
        saw_flop=True,
        profit_chips=-7.0,
        bb_size=0.5,
        max_pot=10.0,
        buy_in_excluded_chips=0.0,
        hero_invested_chips=5.0,
    )


def test_hide_break_even_open_fold_even_if_saw_flop_stale():
    assert not hand_pnl_console_visible(
        saw_flop=True,
        profit_chips=0.0,
        bb_size=0.5,
        hero_invested_chips=0.0,
    )


def test_hide_blind_fold_show_real_loss():
    assert not hand_pnl_console_visible(
        saw_flop=False,
        profit_chips=-0.5,
        bb_size=0.5,
        hero_invested_chips=0.5,
    )
    assert hand_pnl_console_visible(
        saw_flop=True,
        profit_chips=-3.0,
        bb_size=0.5,
        hero_invested_chips=6.0,
    )


def test_preflop_pnl_line_includes_hole_cards():
    assert (
        hand_pnl_console_line(3.0, 0.5, hole_cards=["Ah", "Ac"])
        == "★ Hand: WON +6.0 bb | Ah Ac"
    )
    assert (
        hand_pnl_console_line(-2.0, 0.5, hole_cards=["Ac", "5d"])
        == "★ Hand: LOST -4.0 bb | Ac 5d"
    )


def test_compact_log_shows_fold_to_3bet_hides_open_fold():
    assert compact_preflop_fold_console_visible(
        reason="team_aggressor_partner_premium_fold_to_3bet",
        preflop_3bet=True,
        raised_this_hand=True,
    )
    assert not compact_preflop_fold_console_visible(
        reason="pairs_ak_fold_out_of_range",
        preflop_3bet=False,
        raised_this_hand=False,
    )


def test_preflop_bet_loss_recaps_hand_and_reason_even_if_table_saw_flop():
    lines = [
        "→ preflop raise (team_aggressor_partner_premium_open_4bb) | 5h 7h | board —",
        "→ preflop fold (team_aggressor_partner_premium_fold_to_3bet) | 5h 7h | board —",
    ]
    assert compact_preflop_recap_at_hand_end(
        played_postflop=False,
        preflop_lines=lines,
    )
    assert not compact_preflop_recap_at_hand_end(
        played_postflop=True,
        preflop_lines=lines,
    )
    assert compact_pnl_hole_cards(
        played_postflop=False,
        hole_cards=["5h", "7h"],
    ) == ["5h", "7h"]
    assert (
        hand_pnl_console_line(-2.0, 0.5, hole_cards=["5h", "7h"])
        == "★ Hand: LOST -4.0 bb | 5h 7h"
    )
    assert compact_pnl_hole_cards(
        played_postflop=True,
        hole_cards=["5h", "7h"],
    ) is None


def _decision_snap(**kwargs) -> HandSnapshot:
    base = dict(
        street="flop",
        board_card_count=3,
        pot=13.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        board_cards=["6s", "5d", "7c"],
        hero_hole_cards=["Ah", "9h"],
    )
    base.update(kwargs)
    return HandSnapshot(**base)


def test_compact_decision_line_includes_pot_and_call_amount():
    check = compact_decision_console_line(
        _decision_snap(),
        Action(ActionKind.CHECK, "team_postflop|spec_draw_check"),
    )
    assert check == (
        "→ flop check (team_postflop|spec_draw_check) | Ah 9h | "
        "board 6s 5d 7c | pot 13.00"
    )
    call = compact_decision_console_line(
        _decision_snap(
            action_labels=["FOLD", "CALL", "RAISE"],
            check_call_mode="call",
            to_call=2.5,
            pot=5.0,
            board_cards=["4d", "2d", "7h"],
            hero_hole_cards=["5c", "5d"],
        ),
        Action(ActionKind.CALL, "team_postflop|mine_pair_demoted_call_set_odds"),
    )
    assert call == (
        "→ flop call (team_postflop|mine_pair_demoted_call_set_odds) | 5c 5d | "
        "board 4d 2d 7h | pot 5.00 | call 2.50"
    )


def test_compact_decision_line_includes_raise_size():
    line = compact_decision_console_line(
        _decision_snap(
            street="turn",
            board_card_count=4,
            pot=13.0,
            to_call=4.49,
            board_cards=["3h", "10c", "4c", "Ad"],
            hero_hole_cards=["Qc", "Ac"],
            bet_presets=["33%", "50%", "75%", "100%"],
            bet_preset_amounts=[11.95, 15.79, 21.44, 27.09],
        ),
        Action(
            ActionKind.RAISE,
            "team_postflop|ak_raise_value",
            raise_pot_percent=75,
        ),
    )
    assert line == (
        "→ turn raise (team_postflop|ak_raise_value) | Qc Ac | "
        "board 3h 10c 4c Ad | pot 13.00 | raise 21.44"
    )


def test_showdown_line_lists_villain_hands():
    snap = _decision_snap(
        street="river",
        board_card_count=5,
        board_cards=["6s", "5d", "7c", "5c", "3s"],
        seats={
            "3": SeatSnapshot(
                anchor="3",
                occupied=True,
                name="roddy420",
                hole_cards=["8c", "8d"],
            ),
            "5": SeatSnapshot(
                anchor="5",
                occupied=True,
                name="dontej",
                hole_cards=["As", "Kd"],
            ),
            "8": SeatSnapshot(
                anchor="8",
                occupied=True,
                is_hero=True,
                name="RobJungle2",
                hole_cards=["Ah", "9h"],
            ),
        },
    )
    villains = showdown_villain_hands(snap)
    assert villains == [("roddy420", ["8c", "8d"]), ("dontej", ["As", "Kd"])]
    assert (
        compact_showdown_console_line(villains)
        == "★ Showdown: roddy420 8c 8d · dontej As Kd"
    )


def test_compact_line_includes_hero_position_and_bettor():
    snap = _decision_snap(
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        to_call=2.5,
        pot=5.0,
        opponent_bet=2.5,
        board_cards=["4d", "2d", "7h"],
        hero_hole_cards=["5c", "5d"],
        seats={
            "2": SeatSnapshot(
                anchor="2",
                occupied=True,
                name="Hero",
                is_hero=True,
                street_bet=None,
            ),
            "6": SeatSnapshot(
                anchor="6",
                occupied=True,
                name="dontej",
                street_bet=2.5,
            ),
        },
    )
    line = compact_decision_console_line(
        snap,
        Action(ActionKind.FOLD, "team_postflop|mine_pair_demoted_fold_set_odds"),
        button_anchor=8,
    )
    assert line == (
        "→ flop fold (team_postflop|mine_pair_demoted_fold_set_odds) | BB | "
        "5c 5d | board 4d 2d 7h | pot 5.00 | to call 2.50 | vs HJ dontej 2.50"
    )
    action = compact_seat_action_console_line(
        snap,
        HandLogEvent(
            event="seat_action",
            street="flop",
            board_card_count=3,
            pot=5.0,
            hero_to_act=True,
            action_labels=["FOLD", "CALL", "RAISE"],
            seat_anchor="6",
            seat_name="dontej",
            seat_street_bet=2.5,
            action_kind="bet",
        ),
        button_anchor=8,
    )
    assert action == "  HJ dontej bet 2.50"