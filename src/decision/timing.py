"""Human-like act delays before DOM clicks (pair / simple_preflop / pairs_ak)."""

from __future__ import annotations

import random

from src.decision.action import ActionKind

# Strategies that use street-timed delay before actuation.
HUMAN_DELAY_STRATEGIES: frozenset[str] = frozenset(
    {
        "pair",
        "hu_preflop",
        "chart_preflop",
        "simple_preflop",
        "pairs_ak",
        "pairs_Axs_54s+",
        "team_bobbymack",
        "team_johnbowerisanit",
        "team_vishy",
        "team_robjungle",
    }
)


def uses_human_delay(strategy: str, *, watch: bool) -> bool:
    return strategy in HUMAN_DELAY_STRATEGIES and not watch


def _uses_pairs_ak_check_delay(strategy: str | None) -> bool:
    if strategy is None:
        return False
    return strategy in ("pairs_ak", "pairs_Axs_54s+") or strategy.startswith("team_")


def human_act_delay_s(
    street: str,
    kind: ActionKind,
    *,
    strategy: str | None = None,
    reason: str | None = None,
) -> float:
    """Street-timed delays; preflop fold is snap, preflop call/raise uses full preflop pause."""
    if street == "preflop":
        if strategy is not None and strategy.startswith("team_"):
            if kind == ActionKind.FOLD:
                if reason is not None and "partner_premium" in reason:
                    return 3.0
                return 0.0
            return random.uniform(1.0, 2.0)
        if kind == ActionKind.FOLD:
            return random.uniform(0.0, 0.5)
        if kind in (
            ActionKind.CALL,
            ActionKind.RAISE,
            ActionKind.BET_HALF_POT,
            ActionKind.BET_POT_PERCENT,
        ):
            return random.uniform(0.5, 3.0)
        if kind == ActionKind.CHECK and _uses_pairs_ak_check_delay(strategy):
            return random.uniform(0.5, 3.0)

    if kind == ActionKind.CHECK:
        if _uses_pairs_ak_check_delay(strategy):
            return random.uniform(0.5, 2.0)
        return random.uniform(0.0, 1.0)
    if kind == ActionKind.FOLD:
        return random.uniform(1.0, 2.0)
    lo_hi = {
        "preflop": (0.5, 3.0),
        "flop": (1.0, 3.0),
        "turn": (2.0, 4.0),
        "river": (3.0, 7.0),
    }
    lo, hi = lo_hi.get(street, (0.5, 3.0))
    return random.uniform(lo, hi)