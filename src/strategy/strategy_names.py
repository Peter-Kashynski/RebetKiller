"""CLI strategy ids and names written to session / P&L logs."""

from __future__ import annotations

# Primary id for 22–JJ, suited Axs + 54s+, QQ+/AK.
PAIRS_AXS_54S_PLUS = "pairs_Axs_54s+"

_PAIRS_AXS_ALIASES = frozenset({"pairs_ak", PAIRS_AXS_54S_PLUS})


def is_pairs_axs_54s_plus(strategy: str) -> bool:
    return strategy in _PAIRS_AXS_ALIASES


def strategy_log_name(strategy: str) -> str:
    """Name stored in JSONL (session_start, hand_pnl, decisions)."""
    if strategy in _PAIRS_AXS_ALIASES:
        return PAIRS_AXS_54S_PLUS
    return strategy


def normalize_strategy_for_stats(strategy: str) -> str:
    """Merge legacy log ids into the current name."""
    return strategy_log_name(strategy)


TEAM_ACCOUNTS = frozenset(
    {"team_bobbymack", "team_johnbowerisanit", "team_vishy", "team_robjungle"}
)


def team_account(strategy: str) -> str | None:
    if strategy not in TEAM_ACCOUNTS:
        return None
    return strategy.removeprefix("team_")