import json
from dataclasses import replace

import pytest

from src.decision.pairs_ak_strategy import _implied_win_pool
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot
from src.team import partner as partner_mod

TEAM = {
    "partner_seat_offset": 4,
    "seat_anchors_clockwise": [1, 2, 3, 4, 5, 6, 7, 8],
    "accounts": {
        "bobbymack": {"username": "bobbymack", "partner": "johnbowerisanit"},
        "johnbowerisanit": {"username": "johnbowerisanit", "partner": "bobbymack"},
    },
}


@pytest.fixture
def team_cfg(tmp_path, monkeypatch):
    path = tmp_path / "team.json"
    path.write_text(json.dumps(TEAM), encoding="utf-8")
    monkeypatch.setattr(partner_mod, "_TEAM_PATH", path)
    monkeypatch.setattr(partner_mod, "_cache", None)
    monkeypatch.setattr(partner_mod, "_cache_mtime", -1.0)
    return path


def _snap(**over):
    base = dict(
        street="turn",
        board_card_count=4,
        pot=30.0,
        hero_to_act=True,
        to_call=15.0,
        action_labels=["FOLD", "CALL"],
        check_call_mode="call",
        hero_hole_cards=["Jh", "8s"],
        board_cards=["10h", "Qh", "As", "7s"],
        seats={
            "1": SeatSnapshot(anchor="1", occupied=True, stack=100.0, street_bet=15.0),
            "3": SeatSnapshot(anchor="3", occupied=True, stack=100.0),
            "4": SeatSnapshot(anchor="4", occupied=True, stack=100.0),
            "5": SeatSnapshot(anchor="5", occupied=True, stack=60.0, is_hero=True),
        },
    )
    base.update(over)
    return HandSnapshot(**base)


def test_resolves_partner_by_name(team_cfg):
    snap = _snap()
    snap.seats["5"].name = "bobbymack"
    snap.seats["3"].name = "johnbowerisanit"
    assert partner_mod.resolve_partner_anchor(snap) == "3"


def test_name_match_beats_wrong_offset(team_cfg):
    snap = _snap()
    snap.seats["5"].name = "bobbymack"
    snap.seats["4"].name = "johnbowerisanit"
    assert partner_mod.resolve_partner_anchor(snap) == "4"


def test_falls_back_to_offset_without_names(team_cfg):
    assert partner_mod.resolve_partner_anchor(_snap()) == "1"


def test_no_partner_when_hero_unknown(team_cfg):
    snap = _snap()
    snap.seats["1"].name = "stranger"
    snap.seats["3"].name = "other"
    # hero has no name -> offset fallback still applies
    assert partner_mod.resolve_partner_anchor(snap) == "1"


def test_pool_excludes_partner_stack(team_cfg):
    snap = _snap()
    snap.seats["5"].name = "bobbymack"
    snap.seats["3"].name = "johnbowerisanit"
    snap = replace(snap, partner_anchor="3")
    # 30 pot + 15 call + 100 aggressor + 50 (seat 4) = 195
    assert _implied_win_pool(snap, 15.0) == pytest.approx(195.0)


def test_pool_without_partner_counts_both(team_cfg):
    # 30 + 15 + 100 + 50 + 50 = 245
    assert _implied_win_pool(_snap(), 15.0) == pytest.approx(245.0)