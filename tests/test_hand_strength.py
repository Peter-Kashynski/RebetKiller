from src.poker.hand_strength import has_at_least_pair


def test_pocket_pair_preflop():
    assert has_at_least_pair(hero_hole_cards=["7h", "7c"], board_cards=[])


def test_pairs_board():
    assert has_at_least_pair(hero_hole_cards=["Kc", "9h"], board_cards=["9s", "2d", "Jc"])


def test_no_pair():
    assert not has_at_least_pair(hero_hole_cards=["Kc", "9h"], board_cards=["2s", "3d", "Jc"])