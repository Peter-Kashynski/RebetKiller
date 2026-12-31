"""QQ set-mines with 22-JJ past 100bb; at 100bb or less it stays premium."""
from __future__ import annotations

from src.decision.pairs_ak_strategy import qq_deep_stack, qq_plays_as_small_pair
from src.decision.team_preflop import PREMIUM_KEYS
from src.poker.range_build import pairs_at_least
from src.strategy.pairs_ak_ranges import PREMIUM_PAIRS, SMALL_PAIRS


class _Seat:
    def __init__(self, anchor: str, stack: float, *, hero: bool = False) -> None:
        self.anchor = anchor
        self.stack = stack
        self.is_hero = hero
        self.occupied = True
        self.folded = False
        self.street_bet = 0.0
        self.checked = False
        self.name = ""


class _Snap:
    """Postflop snapshot: no street bets, so the blind size reads as 1.0."""

    def __init__(self, cards: list[str], stacks: list[float]) -> None:
        self.hero_hole_cards = cards
        self.board_cards = ["2c", "7d", "Jh"]
        self.street = "flop"
        self.seats = {
            str(i): _Seat(str(i), s, hero=(i == 1)) for i, s in enumerate(stacks, 1)
        }


def test_qq_is_premium_at_100bb() -> None:
    snap = _Snap(["Qh", "Qd"], [100.0, 100.0])
    assert qq_deep_stack(snap) is False
    assert qq_plays_as_small_pair(snap) is False


def test_qq_set_mines_past_100bb() -> None:
    snap = _Snap(["Qh", "Qd"], [100.0, 160.0])
    assert qq_plays_as_small_pair(snap) is True


def test_kk_stays_premium_however_deep() -> None:
    snap = _Snap(["Kh", "Kd"], [100.0, 400.0])
    assert qq_plays_as_small_pair(snap) is False


def test_static_sets_keep_qq_premium() -> None:
    assert PREMIUM_PAIRS == pairs_at_least("Q")
    assert "QQ" in PREMIUM_PAIRS
    assert "QQ" not in SMALL_PAIRS
    assert "QQ" in PREMIUM_KEYS


def test_team_specials_are_present() -> None:
    import src.decision.team_preflop as team_preflop

    assert hasattr(team_preflop, "_postflop_qq_vs_ak")
    assert hasattr(team_preflop, "_qq_deep")


def test_dispatch_routes_deep_qq_to_the_small_pair_line() -> None:
    import inspect

    from src.decision import pairs_ak_strategy as strategy

    src = inspect.getsource(strategy._decide_pairs_ak_strategy)
    assert "qq_plays_as_small_pair" in src
    assert "_decide_small_pair_preflop" in src
    assert "_decide_small_pair_postflop" in src
