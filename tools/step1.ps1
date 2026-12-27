@'
"""Two-account team preflop. Role is derived per hand, not per process.

Premium (QQ+) limps, then re-raises the partner's raise to 75% pot. Otherwise
hero is the aggressor: open 4bb with any two, 50% pot squeeze if a third party
raises, fold to the partner's re-raise.

force_premium skips the QQ+ gate so the first account to act takes the premium
line with any two cards (testing only).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Literal

from src.config import ROOT
from src.decision.action import Action, ActionKind
from src.decision.chart_preflop import is_preflop_spot
from src.decision.pair_strategy import _can_check, _facing_bet
from src.poker.hole_cards import hole_cards_key
from src.poker.position_8max import infer_bb_size
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot

Role = Literal["aggressor", "premium"]
PREMIUM_KEYS = frozenset({"AA", "KK", "QQ"})
DEFAULT_CFG_PATH = ROOT / "config" / "team" / "team.json"

Fallback = Callable[[HandSnapshot], Action] | None


@dataclass(frozen=True)
class TeamConfig:
    account: str
    hero_username: str = ""
    partner_username: str = ""
    partner_seat_offset: int = 4
    open_to_bb: float = 4.0
    squeeze_pct_pot: int = 50
    premium_reraise_pct_pot: int = 75
    require_partner_name: bool = True
    strict_hero_name: bool = True
    force_premium: bool = False
    seat_anchors_clockwise: tuple[int, ...] = (1, 2, 3, 4, 5, 6, 7, 8)
    source: str = "default"

    @classmethod
    def load(cls, account: str, *, path: Path | None = None) -> TeamConfig:
        cfg_path = path or DEFAULT_CFG_PATH
        if not cfg_path.is_file():
            return cls(account=account, source=f"missing:{cfg_path}")
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        mine = (data.get("accounts") or {}).get(account) or {}
        clockwise = data.get("seat_anchors_clockwise") or [1, 2, 3, 4, 5, 6, 7, 8]
        return cls(
            account=account,
            hero_username=str(mine.get("username", account)),
            partner_username=str(mine.get("partner", "")),
            partner_seat_offset=int(data.get("partner_seat_offset", 4)),
            open_to_bb=float(data.get("open_to_bb", 4.0)),
            squeeze_pct_pot=int(data.get("squeeze_pct_pot", 50)),
            premium_reraise_pct_pot=int(data.get("premium_reraise_pct_pot", 75)),
            require_partner_name=bool(data.get("require_partner_name", True)),
            strict_hero_name=bool(data.get("strict_hero_name", True)),
            force_premium=bool(data.get("force_premium", False)),
            seat_anchors_clockwise=tuple(int(x) for x in clockwise),
            source=str(cfg_path),
        )


def _anchor_int(anchor: str | None) -> int | None:
    if anchor is None:
        return None
    try:
        return int(anchor)
    except (TypeError, ValueError):
        return None


def _hero_seat(snapshot: HandSnapshot) -> SeatSnapshot | None:
    for seat in snapshot.seats.values():
        if seat.is_hero:
            return seat
    return None


def _partner_seat(snapshot: HandSnapshot, team: TeamConfig) -> SeatSnapshot | None:
    """Seat at the configured offset, and only if the display name matches."""
    hero = _hero_seat(snapshot)
    if hero is None:
        return None
    hero_anchor = _anchor_int(hero.anchor)
    if hero_anchor is None:
        return None
    seq = team.seat_anchors_clockwise
    if hero_anchor not in seq:
        return None
    want = seq[(seq.index(hero_anchor) + team.partner_seat_offset) % len(seq)]
    seat = snapshot.seats.get(str(want))
    if seat is None or not seat.occupied:
        return None
    if team.require_partner_name and team.partner_username:
        name = (seat.name or "").strip().lower()
        if not name or name != team.partner_username.strip().lower():
            return None
    return seat


def _hero_name_ok(snapshot: HandSnapshot, team: TeamConfig) -> bool:
    if not (team.strict_hero_name and team.hero_username):
        return True
    hero = _hero_seat(snapshot)
    if hero is None or not hero.name:
        return True
    return hero.name.strip().lower() == team.hero_username.strip().lower()


def _last_raiser_anchor(
    snapshot: HandSnapshot, *, bb_size: float, prefer: str | None = None
) -> str | None:
    """Anchor holding the largest wager above the BB (None = unraised)."""
    threshold = (bb_size if bb_size > 0 else 1.0) + 0.02
    best_bet = threshold
    at_max: list[str] = []
    for seat in snapshot.seats.values():
        if not seat.occupied or seat.folded:
            continue
        bet = seat.street_bet or 0.0
        if bet > best_bet + 0.01:
            best_bet = bet
            at_max = [seat.anchor]
        elif abs(bet - best_bet) <= 0.01 and bet > threshold:
            at_max.append(seat.anchor)
    if not at_max:
        return None
    if prefer is not None and prefer in at_max:
        return prefer
    return at_max[0]


def _hero_raised(snapshot: HandSnapshot, bb: float) -> bool:
    hero = _hero_seat(snapshot)
    return hero is not None and (hero.street_bet or 0.0) > bb + 0.02


def _partner_at_bb(partner: SeatSnapshot, bb: float) -> bool:
    return abs((partner.street_bet or 0.0) - bb) <= 0.03
'@ | Set-Content -Path .\src\decision\team_preflop.py -Encoding utf8