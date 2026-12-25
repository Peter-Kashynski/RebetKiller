from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ActionKind(str, Enum):
    NONE = "none"
    CHECK = "check"
    CALL = "call"
    FOLD = "fold"
    RAISE = "raise"
    BET_HALF_POT = "bet_half_pot"
    BET_POT_PERCENT = "bet_pot_percent"


@dataclass(frozen=True)
class Action:
    kind: ActionKind
    reason: str
    raise_to_bb: float | None = None  # preflop open: click Nbb preset before RAISE
    raise_pot_percent: int | None = None  # 3-bet / iso: click N% pot preset before RAISE