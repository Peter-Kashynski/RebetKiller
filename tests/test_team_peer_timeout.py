import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import src.decision.team_preflop as tp
import src.team.sync as sync
from src.decision.action import ActionKind
from src.decision.team_preflop import TeamConfig, decide_team_preflop
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def _team() -> TeamConfig:
    return TeamConfig(
        account="me",
        hero_username="me",
        partner_username="partner",
        partner_seat_offset=4,
    )


def _snap(hole: list[str]) -> HandSnapshot:
    seats = {
        "2": SeatSnapshot(anchor="2", occupied=True, stack=100.0, street_bet=0.0, is_hero=True, name="me"),
        "5": SeatSnapshot(anchor="5", occupied=True, stack=100.0, street_bet=0.0, is_hero=False, name="partner"),
    }
    return HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=3.0,
        hero_to_act=True,
        action_labels=["CHECK"],
        check_call_mode="check",
        hero_hole_cards=list(hole),
        seats=seats,
        occupied_seat_count=2,
    )


def _clock(monkeypatch, state: str = "pending") -> dict:
    tp._wait_since.clear()
    monkeypatch.setattr(sync, "read_peer_state", lambda account: (state, None))
    clock = {"t": 1000.0}
    monkeypatch.setattr(tp.time, "monotonic", lambda: clock["t"])
    return clock


def test_pending_trash_acts_after_the_short_budget(monkeypatch):
    clock = _clock(monkeypatch)
    snap = _snap(["7d", "2c"])
    assert decide_team_preflop(snap, team=_team()).reason == "team_wait_peer"
    clock["t"] += tp._WAIT_PEER_S_TRASH + 0.05
    action = decide_team_preflop(snap, team=_team())
    assert action.kind != ActionKind.NONE
    assert action.reason.startswith("team_peer_timeout")


def test_pending_pair_gets_the_longer_budget(monkeypatch):
    clock = _clock(monkeypatch)
    snap = _snap(["7d", "7c"])
    assert decide_team_preflop(snap, team=_team()).reason == "team_wait_peer"
    clock["t"] += tp._WAIT_PEER_S_TRASH + 0.05
    assert decide_team_preflop(snap, team=_team()).kind == ActionKind.NONE
    clock["t"] += tp._WAIT_PEER_S_PAIR + 0.05
    assert decide_team_preflop(snap, team=_team()).reason.startswith("team_peer_timeout")


def test_absent_peer_acts_immediately(monkeypatch):
    _clock(monkeypatch, state="absent")
    action = decide_team_preflop(_snap(["7d", "2c"]), team=_team())
    assert action.kind != ActionKind.NONE
    assert action.reason.startswith("team_peer_no_partner")


def test_ready_peer_skips_the_budget(monkeypatch):
    _clock(monkeypatch)
    action = decide_team_preflop(_snap(["7d", "2c"]), team=_team(), peer=["Ah", "Ad"])
    assert action.kind != ActionKind.NONE
    assert not action.reason.startswith("team_peer_timeout")


def test_folded_partner_never_waits(monkeypatch):
    _clock(monkeypatch)
    snap = _snap(["7d", "2c"])
    snap.seats["5"] = SeatSnapshot(
        anchor="5", occupied=True, folded=True, stack=100.0, is_hero=False, name="partner"
    )
    action = decide_team_preflop(snap, team=_team())
    assert action.kind != ActionKind.NONE
    assert action.reason.startswith("team_peer_no_partner")


def test_action_clears_the_budget(monkeypatch):
    clock = _clock(monkeypatch)
    snap = _snap(["7d", "2c"])
    assert decide_team_preflop(snap, team=_team()).reason == "team_wait_peer"
    clock["t"] += 0.05
    assert decide_team_preflop(snap, team=_team(), peer=["Ah", "Ad"]).kind != ActionKind.NONE
    clock["t"] += 0.05
    assert decide_team_preflop(snap, team=_team()).kind == ActionKind.NONE
    clock["t"] += tp._WAIT_PEER_S_TRASH + 0.05
    assert decide_team_preflop(snap, team=_team()).reason.startswith("team_peer_timeout")


def test_trash_budget_is_short():
    assert tp._WAIT_PEER_S_TRASH <= 0.3
