from src.dom.merge import merge_vision_dom
from src.state.hand_state import HandSnapshot


def test_dom_overrides_call_not_check():
    vision = HandSnapshot(
        street="flop",
        board_card_count=3,
        pot=10.0,
        hero_to_act=True,
        action_labels=["FOLD", "CHECK", "BET"],
        check_call_mode="check",
        pot_displayed=10.0,
    )
    dom = {
        "ok": True,
        "pot": 12.0,
        "hero_to_act": True,
        "check_call_mode": "call",
        "to_call": 6.0,
        "action_labels": ["FOLD", "CALL", "RAISE"],
        "player_tcm_color": "global.player.in.container global.primary",
    }
    merged = merge_vision_dom(vision, dom)
    assert merged.street == "flop"
    assert merged.board_card_count == 3
    assert merged.pot == 12.0
    assert merged.check_call_mode == "call"
    assert merged.to_call == 6.0
    assert merged.opponent_bet == 6.0
    assert "CALL" in merged.action_labels
    assert merged.confidence.get("pot_dom") == 1.0


def test_dom_overrides_board():
    vision = HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=4.0,
        hero_to_act=False,
        action_labels=[],
        check_call_mode=None,
        pot_displayed=4.0,
    )
    dom = {
        "ok": True,
        "pot": 4.0,
        "board_card_count": 3,
        "board_cards": ["9s", "Kd", "2h"],
    }
    merged = merge_vision_dom(vision, dom)
    assert merged.street == "flop"
    assert merged.board_card_count == 3
    assert merged.confidence.get("board_dom") == 1.0