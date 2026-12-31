import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.decision.action import ActionKind
from src.decision.team_preflop import TeamConfig, decide_team_preflop
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot

TEAM = TeamConfig(
    account="bobbymack",
    hero_username="bobbymack",
    partner_username="johnbowerisanit",
)
HERO = "2"
PARTNER = "6"


def _snap(*, hero, peer, hero_bet=0.0, peer_bet=0.0, others=(), to_call=0.0, pot=1.5):
    seats = {
        HERO: SeatSnapshot(
            anchor=HERO, occupied=True, stack=100.0, street_bet=hero_bet,
            is_hero=True, name="bobbymack",
        ),
        PARTNER: SeatSnapshot(
            anchor=PARTNER, occupied=True, stack=100.0, street_bet=peer_bet,
            name="johnbowerisanit",
        ),
    }
    for anchor, bet, stack in others:
        seats[anchor] = SeatSnapshot(
            anchor=anchor, occupied=True, stack=stack, street_bet=bet
        )
    free = [a for a in ("8", "7", "6", "2", "1", "3", "4", "5") if a not in seats]
    if len(free) >= 2:
        seats[free[0]] = SeatSnapshot(
            anchor=free[0], occupied=True, stack=100.0, street_bet=0.5
        )
        seats[free[1]] = SeatSnapshot(
            anchor=free[1], occupied=True, stack=100.0, street_bet=1.0
        )
    return HandSnapshot(
        street="preflop", board_card_count=0, pot=pot, hero_to_act=True,
        to_call=to_call, action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call", hero_hole_cards=hero, board_cards=[], seats=seats,
    )


def _act(snap, peer):
    return decide_team_preflop(snap, team=TEAM, peer=peer)


def test_bb_non_premium_raises_the_premium_sb_limp():
    # SB premium limps to the BB; we are BB with 74o and must raise it up.
    snap = _snap(hero=["7d", "4c"], peer=["Qs", "Qh"], hero_bet=1.0, peer_bet=1.0)
    act = _act(snap, ["Qs", "Qh"])
    assert act.kind == ActionKind.RAISE


def test_premium_sb_three_bets_the_bb_raise_at_half_pot(monkeypatch):
    from src.poker.position_8max import TableLayout8

    # Pin the button so the hero resolves to the SB, not the BB.
    monkeypatch.setattr(
        "src.decision.team_preflop._load_table_layout",
        lambda _snap: TableLayout8(button_anchor=(int(HERO) - 2) % 8 + 1),
    )
    # Our SB premium limped, BB raised to 4bb: 3-bet 50% pot.
    snap = _snap(
        hero=["Qs", "Qh"], peer=["7d", "4c"], hero_bet=1.0, peer_bet=4.0, to_call=3.0
    )
    act = _act(snap, ["7d", "4c"])
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 50


def test_premium_flats_a_stranger_open_when_first_to_act():
    snap = _snap(
        hero=["Qs", "Qh"], peer=["7d", "4c"],
        others=[("4", 3.0, 100.0)], to_call=3.0, pot=4.5,
    )
    act = _act(snap, ["7d", "4c"])
    assert act.kind == ActionKind.CALL


def test_non_premium_three_bets_once_the_premium_has_flatted():
    snap = _snap(
        hero=["7d", "4c"], peer=["Qs", "Qh"], peer_bet=3.0,
        others=[("4", 3.0, 100.0)], to_call=3.0, pot=7.5,
    )
    act = _act(snap, ["Qs", "Qh"])
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 50


def test_non_premium_folds_to_open_when_premium_still_behind():
    snap = _snap(
        hero=["7d", "4c"], peer=["Qs", "Qh"],
        others=[("4", 3.0, 100.0)], to_call=3.0, pot=4.5,
    )
    act = _act(snap, ["Qs", "Qh"])
    assert act.kind == ActionKind.FOLD


def test_premium_four_bets_a_stranger_three_bet():
    snap = _snap(
        hero=["Qs", "Qh"], peer=["7d", "4c"],
        others=[("4", 9.0, 100.0), ("5", 3.0, 100.0)], to_call=9.0, pot=13.0,
    )
    act = _act(snap, ["7d", "4c"])
    assert act.kind == ActionKind.RAISE


def test_non_premium_sb_opens_the_blind_war():
    snap = _snap(hero=["7d", "4c"], peer=["Qs", "Qh"], hero_bet=0.5, peer_bet=1.0,
                 to_call=0.5)
    act = _act(snap, ["Qs", "Qh"])
    assert act.kind == ActionKind.RAISE