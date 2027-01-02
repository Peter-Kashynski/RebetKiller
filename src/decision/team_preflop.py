"""Two-account team preflop. Role is derived per hand, not per process.

Premium (QQ+) limps, then re-raises the partner's raise to 75% pot. Otherwise
hero is the aggressor: open 4bb with any two, 50% pot squeeze if a third party
raises, fold to the partner's re-raise.

force_premium skips the QQ+ gate so the first account to act takes the premium
line with any two cards (testing only).
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable, Literal

from src.config import ROOT
from src.decision.action import Action, ActionKind
from src.decision.chart_preflop import is_preflop_spot, _load_table_layout
from src.decision.pair_strategy import _can_check, _facing_bet
from src.poker.hole_cards import hole_cards_key
from src.poker.position_8max import infer_bb_size, hero_position_8max_with_fallback
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot

Role = Literal["aggressor", "premium", "continue", "fold"]
RANK_ORDER = {"AA": 5, "KK": 4, "QQ": 3, "AKs": 2, "AKo": 1}
PREMIUM_KEYS = frozenset(RANK_ORDER)  # QQ leaves this tier past 100bb
DEFAULT_CFG_PATH = ROOT / "config" / "team" / "team.json"

# Peer-wait budget before falling back to the solo decision. Pairs need the
# partner's cards (same-pair fold, blocked set odds); trash only needs to know
# whether the partner is premium, so it waits far less.
_WAIT_PEER_S_PAIR = 2.5
_WAIT_PEER_S_TRASH = 0.25
_wait_since: dict[str, float] = {}

Fallback = Callable[[HandSnapshot], Action] | None


@dataclass(frozen=True)
class TeamConfig:
    account: str
    hero_username: str = ""
    partner_username: str = ""
    partner_seat_offset: int = 4
    open_to_bb: float = 4.0
    fold_to_open_bb: float = 3.0
    squeeze_pct_pot: int = 50
    premium_reraise_pct_pot: int = 75
    partner_3bet_pct_pot: int = 50
    aa_short_caller_bb: float = 100.0
    aa_short_caller_pct_pot: int = 50
    pair_implied_odds: float = 12.0
    blocked_pair_odds: float = 25.0
    blocked_draw_multiplier: float = 1.0
    require_partner_name: bool = True
    allow_any_offset: bool = True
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
            fold_to_open_bb=float(data.get("fold_to_open_bb", 3.0)),
            squeeze_pct_pot=int(data.get("squeeze_pct_pot", 50)),
            premium_reraise_pct_pot=int(data.get("premium_reraise_pct_pot", 75)),
            partner_3bet_pct_pot=int(data.get("partner_3bet_pct_pot", 50)),
            aa_short_caller_bb=float(data.get("aa_short_caller_bb", 100.0)),
            aa_short_caller_pct_pot=int(data.get("aa_short_caller_pct_pot", 50)),
            pair_implied_odds=float(data.get("pair_implied_odds", 12.0)),
            blocked_pair_odds=float(data.get("blocked_pair_odds", 25.0)),
            blocked_draw_multiplier=float(data.get("blocked_draw_multiplier", 1.0)),
            require_partner_name=bool(data.get("require_partner_name", True)),
            allow_any_offset=bool(data.get("allow_any_offset", True)),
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


def _name_matches(seat: SeatSnapshot, team: TeamConfig) -> bool:
    name = (seat.name or "").strip().lower()
    return bool(name) and name == team.partner_username.strip().lower()


def _scan_partner(
    snapshot: HandSnapshot, team: TeamConfig, *, exclude: str
) -> SeatSnapshot | None:
    """Any live seat holding the partner name, nearest the offset first."""
    hero_anchor = _anchor_int(exclude)
    seq = team.seat_anchors_clockwise
    ordered: list[str] = []
    if hero_anchor is not None and hero_anchor in seq:
        start = seq.index(hero_anchor)
        ordered = [str(seq[(start + step) % len(seq)]) for step in range(1, len(seq))]
    else:
        ordered = [str(a) for a in seq]
    for anchor in ordered:
        seat = snapshot.seats.get(anchor)
        if seat is None or not seat.occupied:
            continue
        if _name_matches(seat, team):
            return seat
    return None


def _partner_seat(snapshot: HandSnapshot, team: TeamConfig) -> SeatSnapshot | None:
    """Partner at the configured offset; any live seat when the offset misses."""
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
    named = bool(team.partner_username)
    if seat is not None and seat.occupied:
        if not named or _name_matches(seat, team):
            return seat
    if not team.allow_any_offset or not named:
        return None
    return _scan_partner(snapshot, team, exclude=hero.anchor)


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


def _big_blind_anchor(snapshot: HandSnapshot, bb: float) -> str | None:
    """Anchor holding the forced BB post. Limpers sit at the same size, so
    resolve it from the button (or the unique SB post) instead of the amount."""
    from src.poker.position_8max import TableLayout8, infer_button_from_blinds

    btn = infer_button_from_blinds(snapshot)
    if btn is not None:
        layout = TableLayout8(button_anchor=btn)
        for seat in snapshot.seats.values():
            if not seat.occupied:
                continue
            if layout.position_for_anchor(_anchor_int(seat.anchor) or -1) == "BB":
                return seat.anchor
    if bb <= 0.01:
        return None
    sb = [
        s
        for s in snapshot.seats.values()
        if s.occupied and abs((s.street_bet or 0.0) - bb / 2.0) <= 0.03
    ]
    if len(sb) != 1:
        return None
    seq = TableLayout8(button_anchor=1).seat_anchors_clockwise
    si = _anchor_int(sb[0].anchor)
    if si is None or si not in seq:
        return None
    for step in range(1, len(seq)):
        nxt = str(seq[(seq.index(si) + step) % len(seq)])
        seat = snapshot.seats.get(nxt)
        if seat is not None and seat.occupied and not seat.folded:
            return nxt
    return None


def _partner_is_big_blind(
    snapshot: HandSnapshot, partner: SeatSnapshot, bb: float
) -> bool:
    """Partner's bb-sized bet is the forced post, not a voluntary limp."""
    return _big_blind_anchor(snapshot, bb) == partner.anchor


def _raise_to_bb(snapshot: HandSnapshot, bb: float, team: TeamConfig, reason: str) -> Action:
    stack = (_hero_seat(snapshot) or SeatSnapshot(anchor="0")).stack
    if stack is not None and stack > 0 and bb * team.open_to_bb >= stack:
        return Action(ActionKind.RAISE, f"{reason}_jam", raise_to_bb=team.open_to_bb)
    return Action(ActionKind.RAISE, reason, raise_to_bb=team.open_to_bb)


def _raise_pct(snapshot: HandSnapshot, pct: int, reason: str) -> Action:
    stack = (_hero_seat(snapshot) or SeatSnapshot(anchor="0")).stack
    if stack is not None and stack > 0 and (snapshot.pot or 0.0) * (pct / 100.0) >= stack:
        return Action(ActionKind.RAISE, f"{reason}_jam", raise_pot_percent=pct)
    return Action(ActionKind.RAISE, reason, raise_pot_percent=pct)

def _fallback(snapshot: HandSnapshot, fallback: Fallback, reason: str) -> Action:
    if fallback is None:
        from src.decision.check_down import decide_check_down

        fallback = decide_check_down
    action = fallback(snapshot)
    if action.kind == ActionKind.NONE:
        return action
    return Action(
        action.kind,
        f"{reason}|{action.reason}",
        action.raise_to_bb,
        action.raise_pot_percent,
    )


def _score(cards: list[str]) -> int:
    return RANK_ORDER.get(hole_cards_key(cards) or "", 0)


def _acted_first(snapshot: HandSnapshot, partner: SeatSnapshot, bb: float) -> str:
    """Who acts first of the two: 'hero' or 'partner'."""
    hero = _hero_seat(snapshot)
    hb = (hero.street_bet or 0.0) if hero is not None else 0.0
    pb = partner.street_bet or 0.0
    if pb > bb + 0.02:
        return "partner"
    if hb > bb + 0.02:
        return "hero"
    from src.poker.position_8max import hero_is_big_blind_preflop

    if _partner_is_big_blind(snapshot, partner, bb):
        return "hero"
    if hero_is_big_blind_preflop(snapshot, None):
        return "partner"
    if hb > 0.05 and abs(hb - bb / 2.0) <= 0.03:
        return "hero"
    if pb >= bb - 0.03:
        return "partner"
    return "hero"


def _rank_of(card: str) -> int | None:
    from src.poker.hand_strength import card_rank

    return card_rank(card)


def _is_pocket_pair(key: str | None) -> bool:
    return bool(key) and len(key) == 2 and key[0] == key[1]


def _pair_blocked_override(
    snapshot: HandSnapshot, peer: list[str] | None, team: TeamConfig
) -> Action | None:
    """Fold small pairs whose set odds the partner has cut. None = normal rules."""
    if snapshot.street != "preflop" or peer is None:
        return None
    hero_key = hole_cards_key(snapshot.hero_hole_cards)
    if not _is_pocket_pair(hero_key) or (
        hero_key in PREMIUM_KEYS and not (hero_key == "QQ" and _qq_deep(snapshot))
    ):
        return None
    peer_key = hole_cards_key(peer)
    if peer_key == hero_key:
        return Action(ActionKind.FOLD, f"team_same_pair_{hero_key}")
    hero_rank = _rank_of(snapshot.hero_hole_cards[0])
    if hero_rank is None or not any(_rank_of(c) == hero_rank for c in peer):
        return None
    to_call = snapshot.to_call or 0.0
    if to_call <= 0.01:
        return None
    from src.decision.pairs_ak_strategy import _implied_win_pool

    need = to_call * team.blocked_pair_odds
    if need <= _implied_win_pool(snapshot, to_call) + 0.05:
        return None
    return Action(ActionKind.FOLD, f"team_pair_blocked_{hero_key}")


def _has_five_run(ranks: set[int]) -> bool:
    for low in range(2, 11):
        if all(x in ranks for x in range(low, low + 5)):
            return True
    return all(x in ranks for x in (14, 2, 3, 4, 5))


def _straight_out_ranks(hole: list[str], board: list[str]) -> set[int]:
    """Ranks that complete a straight with what is already visible."""
    from src.poker.hand_strength import card_rank

    have = {card_rank(c) for c in hole} | {card_rank(c) for c in board}
    have.discard(None)
    outs: set[int] = set()
    for rank in range(2, 15):
        if rank in have:
            continue
        if _has_five_run(have | {rank}):
            outs.add(rank)
    return outs


_SUITS = "cdhs"
_RANK_CHARS = "23456789TJQKA"


def _rank_char(rank: int) -> str:
    return _RANK_CHARS[rank - 2]


def _out_cards(hole: list[str], board: list[str]) -> set[str]:
    """Exact cards that improve hero's draw, as lower-case codes."""
    from src.poker.hand_strength import card_rank

    visible = {c.strip().lower() for c in hole + board}
    hole_suits = [c.strip()[-1:].lower() for c in hole]
    board_suits = [c.strip()[-1:].lower() for c in board]
    out: set[str] = set()

    def add_ranks(ranks: set[int]) -> None:
        for rank in ranks:
            for suit in _SUITS:
                card = (_rank_char(rank) + suit).lower()
                if card not in visible:
                    out.add(card)

    for suit in set(hole_suits):
        if hole_suits.count(suit) >= 2 and board_suits.count(suit) == 2:
            for rank in range(2, 15):
                card = (_rank_char(rank) + suit).lower()
                if card not in visible:
                    out.add(card)

    add_ranks(_straight_out_ranks(hole, board))

    hole_ranks = {card_rank(c) for c in hole}
    hole_ranks.discard(None)
    if len(hole) == 2 and len(hole_ranks) == 1:
        boat = set(hole_ranks) | {card_rank(c) for c in board if card_rank(c)}
        add_ranks(boat)

    return out


def _dead_outs(hole: list[str], board: list[str], peer: list[str]) -> int:
    """Partner cards sitting on hero's live out cards."""
    peer_cards = {c.strip().lower() for c in peer}
    return len(_out_cards(hole, board) & peer_cards)


def _hit_probability(cards_to_come: int, outs: int, unseen: int) -> float:
    """Chance of hitting at least one out over the remaining cards."""
    if outs <= 0 or unseen <= 0 or cards_to_come <= 0:
        return 0.0
    miss = 1.0
    for i in range(cards_to_come):
        remaining = unseen - i
        if remaining <= 0:
            break
        miss *= max(0.0, (remaining - outs) / remaining)
    return 1.0 - miss

def _without_partner_stack(snapshot: HandSnapshot, partner_anchor: str) -> HandSnapshot:
    """Copy with the partner's stack zeroed — their chips are not winnable."""
    seat = snapshot.seats.get(partner_anchor)
    if seat is None or not seat.stack:
        return snapshot
    seats = dict(snapshot.seats)
    seats[partner_anchor] = replace(seat, stack=0.0)
    return replace(snapshot, seats=seats)


def _set_odds_partner_blocked(
    snapshot: HandSnapshot, peer: list[str] | None, team: TeamConfig, action: Action
) -> Action | None:
    """Set-odds call whose set outs the partner holds: refold at the reduced odds."""
    if peer is None or action.kind != ActionKind.CALL:
        return None
    if "call_set_odds" not in action.reason:
        return None
    hole = snapshot.hero_hole_cards
    key = hole_cards_key(hole)
    if not key or len(key) != 2 or key[0] != key[1]:
        return None
    from src.poker.hand_eval import clean_set_mine_outs

    total = clean_set_mine_outs(hole_cards=hole, board_cards=snapshot.board_cards)
    if total <= 0:
        return None
    visible = {c.strip().lower() for c in hole + snapshot.board_cards}
    peer_cards = {c.strip().lower() for c in peer}
    rank_char = key[0].lower()
    live = sum(
        1
        for suit in _SUITS
        if (rank_char + suit) not in visible
        and (rank_char + suit) not in peer_cards
    )
    if live >= total:
        return None
    if live <= 0:
        return Action(ActionKind.FOLD, f"team_set_odds_blocked_{key}")
    from src.decision.pairs_ak_strategy import _implied_win_pool

    to_call = snapshot.to_call or 0.0
    need = to_call * team.blocked_pair_odds * (total / live)
    if need <= _implied_win_pool(snapshot, to_call) + 0.05:
        return None
    return Action(ActionKind.FOLD, f"team_set_odds_blocked_{key}")


def _draw_blocked_override(
    snapshot: HandSnapshot, peer: list[str] | None, team: TeamConfig
) -> Action | None:
    """Corrected draw odds when the partner holds hero's outs. None = normal rules."""
    if snapshot.street not in ("flop", "turn") or peer is None:
        return None
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if len(hole) < 2 or not board:
        return None
    to_call = snapshot.to_call or 0.0
    if to_call <= 0.01:
        return None
    from src.decision import pairs_ak_strategy as pa
    from src.poker.hand_eval import one_card_draw_completes_other_two_card_straights
    from src.strategy.pairs_ak_ranges import (
        ONE_CARD_SHARED_STRAIGHT_ODDS_MULT,
        SPEC_DRAW_ODDS_STRICTNESS,
    )

    outs_set = _out_cards(hole, board)
    if not outs_set:
        return None
    cards_to_come = 1
    dead = len(outs_set & {c.strip().lower() for c in peer})
    if dead <= 0:
        return None
    outs = len(outs_set)
    unseen = (47 if len(board) == 3 else 46) - dead
    effective = max(0, outs - dead)
    p = _hit_probability(cards_to_come, effective, unseen)
    if p <= 0.0:
        return Action(ActionKind.FOLD, f"team_draw_blocked_{outs}to{effective}")
    pool = pa._implied_win_pool(snapshot, to_call)
    strictness = SPEC_DRAW_ODDS_STRICTNESS
    if one_card_draw_completes_other_two_card_straights(
        hole_cards=hole, board_cards=board
    ):
        strictness *= ONE_CARD_SHARED_STRAIGHT_ODDS_MULT
    need = (to_call / p) * strictness * team.blocked_draw_multiplier
    if pool + 0.05 >= need:
        return None
    return Action(ActionKind.FOLD, f"team_draw_blocked_{outs}to{effective}")


def _raise_tiers(snapshot: HandSnapshot, bb: float) -> int:
    from src.poker.position_8max import preflop_raise_tiers

    return len(preflop_raise_tiers(snapshot, bb_size=bb))


def _qq_deep(snapshot: HandSnapshot) -> bool:
    """Any live stack past 100bb, where QQ stops being premium."""
    from src.decision.pairs_ak_strategy import qq_deep_stack

    return qq_deep_stack(snapshot)


def _role_for_hand(
    snapshot: HandSnapshot,
    partner: SeatSnapshot,
    raiser: str | None,
    bb: float,
    team: TeamConfig,
    peer: list[str] | None = None,
) -> tuple[Role | None, str]:
    """Role from hand strength (card mode) or from QQ+ (normal mode)."""
    hero_key_pre = hole_cards_key(snapshot.hero_hole_cards)
    premium_hand = hero_key_pre in PREMIUM_KEYS and not (
        hero_key_pre == "QQ" and _qq_deep(snapshot)
    )
    if peer is None:
        return None, "team_wait_peer"
    peer_key_pre = hole_cards_key(peer)
    peer_premium = peer_key_pre in PREMIUM_KEYS and not (
        peer_key_pre == "QQ" and _qq_deep(snapshot)
    )
    both_premium = premium_hand and peer_premium
    if not (team.force_premium or premium_hand or peer_premium):
        return None, "team_no_premium"
    hero_premium = True
    if team.force_premium:
        hero_score = _score(snapshot.hero_hole_cards)
        peer_score = _score(peer)
        if hero_score == peer_score:
            hero_premium = _acted_first(snapshot, partner, bb) != "partner"
        else:
            hero_premium = hero_score > peer_score
        if not hero_premium:
            return "aggressor", "team_aggressor_lower"
    elif both_premium:
        if _raise_tiers(snapshot, bb) < 3 and (
            _hero_raised(snapshot, bb)
            or _acted_first(snapshot, partner, bb) == "hero"
        ):
            return "aggressor", "team_aggressor_both_premium"
    elif not premium_hand:
        if raiser is not None and raiser != partner.anchor:
            return "aggressor", "team_aggressor_vs_open"
        return "aggressor", "team_aggressor_partner_premium"
    if hero_premium and _hero_raised(snapshot, bb) and _raise_tiers(snapshot, bb) >= 3:
        if premium_hand and hole_cards_key(snapshot.hero_hole_cards) in (
            "AA", "KK", "QQ"
        ):
            return "continue", "team_premium_4bet_call"
        return "fold", "team_premium_4bet_fold_ak"
    if raiser is None:
        # The partner's own BB post is not a limp: nobody has voluntarily acted
        # in front of the premium, so limp and re-raise instead of opening.
        partner_limped = _partner_at_bb(partner, bb) and not _partner_is_big_blind(
            snapshot, partner, bb
        )
        if partner_limped and not both_premium:
            return "aggressor", "team_aggressor_partner_limped"
        return "premium", ("team_premium" if premium_hand else "team_premium_stronger")
    if raiser == partner.anchor:
        return ("premium" if hero_premium else "aggressor"), "team_premium_3bet"
    # A third party has the last raise.
    if hero_premium:
        if _raise_tiers(snapshot, bb) >= 2:
            return "premium", "team_premium_4bet_vs_3bet"
        return "premium", "team_premium_flat_open"
    return "aggressor", "team_aggressor_vs_open"


def _postflop_qq_vs_ak(snapshot: HandSnapshot, peer: list[str]) -> Action | None:
    """Flop rules when the team holds QQ and AK together. None = normal rules."""
    if snapshot.street != "flop" or not snapshot.hero_to_act:
        return None
    from src.poker.hand_strength import card_rank

    hero_key = hole_cards_key(snapshot.hero_hole_cards)
    peer_key = hole_cards_key(peer)
    if {hero_key, peer_key} not in ({"QQ", "AKs"}, {"QQ", "AKo"}):
        return None
    ranks = {card_rank(c) for c in snapshot.board_cards}
    ak_paired = bool(ranks & {14, 13})
    qq_set = 12 in ranks
    hero_is_ak = hero_key in ("AKs", "AKo")
    facing = _facing_bet(snapshot)
    if ak_paired and not qq_set:
        if hero_is_ak:
            if facing:
                return Action(ActionKind.CALL, "team_flop_ak_paired_call")
            return Action(ActionKind.BET_HALF_POT, "team_flop_ak_paired_bet")
        if facing:
            return Action(ActionKind.FOLD, "team_flop_ak_paired_qq_fold")
        return Action(ActionKind.CHECK, "team_flop_ak_paired_qq_check")
    if not ak_paired:
        if hero_is_ak:
            if facing:
                return Action(ActionKind.FOLD, "team_flop_qq_overpair_ak_fold")
            return Action(ActionKind.CHECK, "team_flop_qq_overpair_ak_check")
        if facing:
            return Action(ActionKind.CALL, "team_flop_qq_overpair_qq_call")
        return Action(ActionKind.BET_HALF_POT, "team_flop_qq_overpair_bet")
    return None


def _max_other_bet(snapshot: HandSnapshot, partner: SeatSnapshot) -> float:
    """Largest wager from anyone other than hero and the partner."""
    best = 0.0
    for seat in snapshot.seats.values():
        if not seat.occupied or seat.folded or seat.is_hero:
            continue
        if seat.anchor == partner.anchor:
            continue
        best = max(best, seat.street_bet or 0.0)
    return best


def _max_other_bet(snapshot: HandSnapshot, partner: SeatSnapshot) -> float:
    """Largest wager from anyone other than hero and the partner."""
    best = 0.0
    for seat in snapshot.seats.values():
        if not seat.occupied or seat.folded or seat.is_hero:
            continue
        if seat.anchor == partner.anchor:
            continue
        best = max(best, seat.street_bet or 0.0)
    return best


def _partner_matched_open(snapshot: HandSnapshot, partner: SeatSnapshot) -> bool:
    """The partner has already called the open, so it is behind us, not ahead.

    When the tracker names the preflop raiser, that decides it: a raiser who is
    not the partner means the partner called. Otherwise the wager size decides,
    and a tie reads as a call.
    """
    other = _max_other_bet(snapshot, partner)
    if other <= 0.05:
        return False
    pfr = snapshot.preflop_raiser_anchor
    if pfr is not None:
        return pfr != partner.anchor
    return (partner.street_bet or 0.0) >= other - 0.02



def _top_other_anchor(
    snapshot: HandSnapshot, partner: SeatSnapshot, bb: float
) -> str | None:
    """Anchor with the largest wager from a third party."""
    best: str | None = None
    best_bet = bb + 0.02
    for seat in snapshot.seats.values():
        if not seat.occupied or seat.folded or seat.is_hero:
            continue
        if seat.anchor == partner.anchor:
            continue
        bet = seat.street_bet or 0.0
        if bet > best_bet + 0.01:
            best_bet = bet
            best = seat.anchor
    return best


def _aggressor(
    snapshot: HandSnapshot,
    partner: SeatSnapshot,
    raiser: str | None,
    bb: float,
    team: TeamConfig,
    role_reason: str,
    peer: list[str] | None = None,
) -> Action:
    if raiser == partner.anchor:
        if (
            hole_cards_key(snapshot.hero_hole_cards) in ("AKs", "AKo")
            and peer is not None
            and hole_cards_key(peer) == "QQ"
        ):
            return Action(ActionKind.CALL, f"{role_reason}_call_ak_vs_qq")
        return Action(ActionKind.FOLD, f"{role_reason}_fold_to_3bet")
    if raiser is None:
        return _raise_to_bb(snapshot, bb, team, f"{role_reason}_open_4bb")
    if role_reason == "team_aggressor_vs_open":
        # Second to act with the premium already in: 3-bet. Premium still to
        # act behind: fold and leave it to them.
        if _partner_matched_open(snapshot, partner):
            return _raise_pct(
                snapshot, team.partner_3bet_pct_pot, f"{role_reason}_3bet"
            )
        if _max_other_bet(snapshot, partner) >= bb * team.fold_to_open_bb - 0.01:
            return Action(ActionKind.FOLD, f"{role_reason}_fold_to_open")
        return _raise_pct(
            snapshot, team.squeeze_pct_pot, f"{role_reason}_squeeze"
        )
    if _partner_at_bb(partner, bb):
        return Action(ActionKind.FOLD, f"{role_reason}_fold_to_raise")
    if _max_other_bet(snapshot, partner) >= bb * team.fold_to_open_bb - 0.01:
        return Action(ActionKind.FOLD, f"{role_reason}_fold_to_open")
    return _raise_pct(snapshot, team.squeeze_pct_pot, f"{role_reason}_squeeze_{raiser}")


def _premium(
    snapshot: HandSnapshot,
    partner: SeatSnapshot,
    raiser: str | None,
    team: TeamConfig,
    fallback: Fallback,
    role_reason: str,
) -> Action:
    if role_reason == "team_premium_flat_open":
        if _facing_bet(snapshot):
            return Action(ActionKind.CALL, f"{role_reason}_call")
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, f"{role_reason}_check")
        return Action(ActionKind.CALL, f"{role_reason}_call_heuristic")
    if raiser == partner.anchor:
        bb = infer_bb_size(snapshot) or 0.0
        pct = team.premium_reraise_pct_pot
        if _raise_tiers(snapshot, bb) >= 2:
            # Partner 3-bet the stranger's open: 4-bet, do not call.
            return _raise_pct(snapshot, pct, f"{role_reason}_4bet_{pct}")
        return _raise_pct(snapshot, pct, f"{role_reason}_3bet_{pct}")
    if raiser is None:
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, f"{role_reason}_limp_check")
        if _facing_bet(snapshot):
            return Action(ActionKind.CALL, f"{role_reason}_limp_call")
        return Action(ActionKind.CALL, f"{role_reason}_limp_call_heuristic")
    bb = infer_bb_size(snapshot) or 0.0
    pct = team.premium_reraise_pct_pot
    return _raise_pct(snapshot, pct, f"{role_reason}_3bet_{pct}")


def decide_team_preflop(
    snapshot: HandSnapshot,
    *,
    team: TeamConfig,
    fallback: Fallback = None,
    peer: list[str] | None = None,
) -> Action:
    """Wrapper: the peer budget is per account and only clears on an action."""
    action = _decide_team_preflop_inner(
        snapshot, team=team, fallback=fallback, peer=peer
    )
    if action.kind != ActionKind.NONE:
        _wait_since.pop(team.account, None)
    return action


def _decide_team_preflop_inner(
    snapshot: HandSnapshot,
    *,
    team: TeamConfig,
    fallback: Fallback = None,
    peer: list[str] | None = None,
) -> Action:
    if not snapshot.hero_to_act:
        return Action(ActionKind.NONE, "team_waiting")
    if len(snapshot.hero_hole_cards) < 2:
        return Action(ActionKind.NONE, "team_unknown_hole_cards")
    if peer is None:
        from src.team.sync import read_peer_state

        state, cards = read_peer_state(team.partner_username)
        peer = cards
    else:
        state = "ready"
    if peer is None and is_preflop_spot(snapshot):
        # No file and no partner seat both mean nothing is coming: act now.
        early = _partner_seat(snapshot, team)
        if early is None or early.folded or state == "absent":
            return _fallback(snapshot, fallback, "team_peer_no_partner")
        key = team.account
        budget = (
            _WAIT_PEER_S_PAIR
            if _is_pocket_pair(hole_cards_key(snapshot.hero_hole_cards) or "")
            else _WAIT_PEER_S_TRASH
        )
        started = _wait_since.setdefault(key, time.monotonic())
        if time.monotonic() - started < budget:
            return Action(ActionKind.NONE, "team_wait_peer")
        return _fallback(snapshot, fallback, "team_peer_timeout")
    # No clearing on sight: a flickering peer file must not restart the budget.
    # The key is per hole cards, so a new hand starts a fresh one anyway.
    if not is_preflop_spot(snapshot):
        post_partner = _partner_seat(snapshot, team)
        if post_partner is not None and not post_partner.folded:
            pool_snap = _without_partner_stack(snapshot, post_partner.anchor)
            if peer is not None and not _qq_deep(pool_snap):
                special = _postflop_qq_vs_ak(pool_snap, peer)
                if special is not None:
                    return special
                draw = _draw_blocked_override(pool_snap, peer, team)
                if draw is not None:
                    return draw
            action = _fallback(pool_snap, fallback, "team_postflop")
            blocked = _set_odds_partner_blocked(pool_snap, peer, team, action)
            return blocked if blocked is not None else action
        return _fallback(snapshot, fallback, "team_postflop")
    if not _hero_name_ok(snapshot, team):
        return _fallback(snapshot, fallback, "team_hero_name_mismatch")

    from src.decision.pairs_ak_strategy import aq_preflop_override

    aq = aq_preflop_override(snapshot)
    if aq is not None:
        return aq

    partner = _partner_seat(snapshot, team)
    if partner is None:
        # Nobody by the partner's name is seated: a peer file left over from an
        # earlier hand must not invent a partner.
        return _fallback(snapshot, fallback, "team_no_partner")
    if partner.folded:
        return _fallback(snapshot, fallback, "team_partner_folded")

    bb = infer_bb_size(snapshot)
    raiser = _last_raiser_anchor(snapshot, bb_size=bb, prefer=partner.anchor)
    if (
        raiser == partner.anchor
        and _partner_matched_open(snapshot, partner)
        and (partner.street_bet or 0.0) <= _max_other_bet(snapshot, partner) + 0.02
    ):
        raiser = _top_other_anchor(snapshot, partner, bb) or raiser
    role, role_reason = _role_for_hand(snapshot, partner, raiser, bb, team, peer)
    if role is None:
        if role_reason == "team_wait_peer":
            return Action(ActionKind.NONE, "team_wait_peer")
        override = _pair_blocked_override(snapshot, peer, team)
        if override is not None:
            return override
        return _fallback(snapshot, fallback, role_reason)
    if role == "continue":
        return Action(ActionKind.CALL, role_reason)
    if role == "fold":
        return Action(ActionKind.FOLD, role_reason)
    if role == "aggressor":
        return _aggressor(snapshot, partner, raiser, bb, team, role_reason, peer)
    return _premium(snapshot, partner, raiser, team, fallback, role_reason)