from src.decision.action import ActionKind
from src.decision.timing import HUMAN_DELAY_STRATEGIES, human_act_delay_s, uses_human_delay


def test_pairs_ak_uses_human_delay_when_executing():
    assert "pairs_ak" in HUMAN_DELAY_STRATEGIES
    assert uses_human_delay("pairs_ak", watch=False)
    assert not uses_human_delay("pairs_ak", watch=True)
    assert uses_human_delay("simple_preflop", watch=False)


def test_human_act_delay_bounds():
    for street in ("preflop", "flop", "turn", "river"):
        d = human_act_delay_s(street, ActionKind.CALL)
        assert 0.5 <= d <= 7.0
    assert 0.0 <= human_act_delay_s("flop", ActionKind.CHECK) <= 1.0
    for _ in range(20):
        d = human_act_delay_s("turn", ActionKind.CHECK, strategy="pairs_ak")
        assert 0.5 <= d <= 2.0
    for _ in range(20):
        d = human_act_delay_s("turn", ActionKind.CHECK, strategy="team_vishy")
        assert 0.5 <= d <= 2.0
    assert 1.0 <= human_act_delay_s("flop", ActionKind.FOLD) <= 2.0
    assert 0.0 <= human_act_delay_s("preflop", ActionKind.FOLD) <= 0.5
    for _ in range(10):
        d_call = human_act_delay_s("preflop", ActionKind.CALL)
        assert 0.5 <= d_call <= 3.0
        d_raise = human_act_delay_s("preflop", ActionKind.RAISE, strategy="pairs_ak")
        assert 0.5 <= d_raise <= 3.0
    d_bet = human_act_delay_s("turn", ActionKind.BET_POT_PERCENT)
    assert 2.0 <= d_bet <= 4.0