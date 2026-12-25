from src.dom.snapshot_from_dom import snapshot_from_dom


def test_dom_call_snapshot():
    snap = snapshot_from_dom(
        {
            "ok": True,
            "pot": 12.0,
            "hero_to_act": True,
            "check_call_mode": "call",
            "to_call": 6.0,
            "action_labels": ["FOLD", "CALL", "RAISE"],
            "player_tcm_color": "global.player.in.container global.primary",
            "board_card_count": 3,
            "board_cards": ["2h", "7d", "Jc"],
        }
    )
    assert snap.street == "flop"
    assert snap.pot == 12.0
    assert snap.check_call_mode == "call"
    assert snap.to_call == 6.0
    assert snap.confidence.get("dom") == 1.0


def test_dom_stale_center_pot_uses_effective():
    snap = snapshot_from_dom(
        {
            "ok": True,
            "pot": 8,
            "pot_center": 3,
            "pot_effective": 8,
            "pot_displayed": 3,
            "hero_to_act": True,
            "check_call_mode": "call",
            "to_call": 4,
            "action_labels": ["FOLD", "CALL"],
            "board_card_count": 0,
        }
    )
    assert snap.pot == 8
    assert snap.pot_displayed == 3


def test_dom_board_and_hole_cards():
    snap = snapshot_from_dom(
        {
            "ok": True,
            "pot": 34.0,
            "board_card_count": 3,
            "board_cards": ["Kh", "9d", "4c"],
            "hero_hole_cards": ["As", "Ad"],
            "hero_to_act": True,
            "check_call_mode": "check",
            "action_labels": ["FOLD", "CHECK"],
        }
    )
    assert snap.board_cards == ["Kh", "9d", "4c"]
    assert snap.hero_hole_cards == ["As", "Ad"]
    snap_sd = snapshot_from_dom(
        {
            "ok": True,
            "pot": 50.0,
            "board_card_count": 5,
            "board_cards": ["Kh", "9d", "4c", "2h", "7s"],
            "hero_hole_cards": ["As", "Ad"],
            "opponent_hole_cards": ["5c", "8s"],
            "hero_to_act": False,
            "action_labels": [],
        }
    )
    assert snap_sd.opponent_hole_cards == ["5c", "8s"]


def test_dom_phantom_board_count_without_cards_is_preflop():
    snap = snapshot_from_dom(
        {
            "ok": True,
            "pot": 3.0,
            "board_card_count": 5,
            "board_cards": [],
            "hero_hole_cards": ["8h", "4h"],
            "hero_to_act": True,
            "check_call_mode": "call",
            "to_call": 1.0,
            "action_labels": ["FOLD", "CALL", "RAISE"],
        }
    )
    assert snap.board_card_count == 0
    assert snap.street == "preflop"
    assert snap.board_cards == []
    assert snap.confidence.get("board_cards_dom") == 0.0


def test_dom_postflop_pot_adds_center_and_seat_bets():
    snap = snapshot_from_dom(
        {
            "ok": True,
            "pot": 30,
            "pot_center": 4,
            "pot_effective": 30,
            "pot_displayed": 4,
            "board_card_count": 3,
            "hero_to_act": True,
            "check_call_mode": "check",
            "action_labels": ["FOLD", "CHECK"],
        }
    )
    assert snap.pot == 30