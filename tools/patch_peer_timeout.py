from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
TP = ROOT / "src" / "decision" / "team_preflop.py"
SYNC = ROOT / "src" / "team" / "sync.py"
MAIN = ROOT / "src" / "main.py"

TEST = '''import sys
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


def _clock(monkeypatch) -> dict:
    tp._wait_since.clear()
    monkeypatch.setattr(sync, "read_peer", lambda account: None)
    clock = {"t": 1000.0}
    monkeypatch.setattr(tp.time, "monotonic", lambda: clock["t"])
    return clock


def test_trash_acts_after_one_second(monkeypatch):
    clock = _clock(monkeypatch)
    snap = _snap(["7d", "2c"])
    assert decide_team_preflop(snap, team=_team()).reason == "team_wait_peer"
    clock["t"] += 1.2
    action = decide_team_preflop(snap, team=_team())
    assert action.kind != ActionKind.NONE
    assert action.reason.startswith("team_peer_timeout")


def test_pair_gets_the_longer_budget(monkeypatch):
    clock = _clock(monkeypatch)
    snap = _snap(["7d", "7c"])
    assert decide_team_preflop(snap, team=_team()).reason == "team_wait_peer"
    clock["t"] += 1.2
    assert decide_team_preflop(snap, team=_team()).kind == ActionKind.NONE
    clock["t"] += 1.5
    assert decide_team_preflop(snap, team=_team()).reason.startswith("team_peer_timeout")


def test_peer_present_skips_the_budget(monkeypatch):
    tp._wait_since.clear()
    clock = {"t": 1000.0}
    monkeypatch.setattr(tp.time, "monotonic", lambda: clock["t"])
    action = decide_team_preflop(
        _snap(["7d", "2c"]), team=_team(), peer=["Ah", "Ad"]
    )
    assert action.kind != ActionKind.NONE
    assert not action.reason.startswith("team_peer_timeout")
'''


def sub_once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{label}: expected 1 hit, got {n}")
    return text.replace(old, new)


tp = TP.read_text(encoding="utf-8")
tp = sub_once(tp, "import json\n", "import json\nimport time\n", "import time")
tp = sub_once(
    tp,
    'DEFAULT_CFG_PATH = ROOT / "config" / "team" / "team.json"\n',
    'DEFAULT_CFG_PATH = ROOT / "config" / "team" / "team.json"\n'
    "\n"
    "# Peer-wait budget before falling back to the solo decision. Pairs need the\n"
    "# partner's cards (same-pair fold, blocked set odds); trash only needs to know\n"
    "# whether the partner is premium, so it waits far less.\n"
    "_WAIT_PEER_S_PAIR = 2.5\n"
    "_WAIT_PEER_S_TRASH = 1.0\n"
    "_wait_since: dict[tuple[str, str], float] = {}\n",
    "budget constants",
)
tp = sub_once(
    tp,
    "    if peer is None:\n"
    "        from src.team.sync import read_peer\n"
    "\n"
    "        peer = read_peer(team.partner_username)\n"
    "    if not is_preflop_spot(snapshot):\n",
    "    if peer is None:\n"
    "        from src.team.sync import read_peer\n"
    "\n"
    "        peer = read_peer(team.partner_username)\n"
    "    if peer is None and is_preflop_spot(snapshot):\n"
    "        key = (team.account, hole_cards_key(snapshot.hero_hole_cards) or \"\")\n"
    "        budget = _WAIT_PEER_S_PAIR if _is_pocket_pair(key[1]) else _WAIT_PEER_S_TRASH\n"
    "        started = _wait_since.setdefault(key, time.monotonic())\n"
    "        if time.monotonic() - started < budget:\n"
    "            return Action(ActionKind.NONE, \"team_wait_peer\")\n"
    "        return _fallback(snapshot, fallback, \"team_peer_timeout\")\n"
    "    if peer is not None:\n"
    "        for stale in [k for k in _wait_since if k[0] == team.account]:\n"
    "            _wait_since.pop(stale, None)\n"
    "    if not is_preflop_spot(snapshot):\n",
    "peer budget",
)
TP.write_text(tp, encoding="utf-8")

sy = SYNC.read_text(encoding="utf-8")
sy = sub_once(sy, "MAX_AGE_S = 30.0", "MAX_AGE_S = 8.0", "peer age")
SYNC.write_text(sy, encoding="utf-8")

main_txt = MAIN.read_text(encoding="utf-8")
main_txt = sub_once(
    main_txt,
    "        snap, events = tracker.update(raw)\n",
    "        if strategy in TEAM_ACCOUNTS and len(raw.hero_hole_cards) >= 2:\n"
    "            from src.team.sync import publish\n"
    "\n"
    "            publish(team_cfg.account, raw.hero_hole_cards)\n"
    "        snap, events = tracker.update(raw)\n",
    "publish reorder",
)
old_publish = re.compile(
    r"\n        if \(\n"
    r"            strategy in TEAM_ACCOUNTS\n"
    r"            and len\(snap\.hero_hole_cards\) >= 2\n"
    r"        \):\n"
    r"            from src\.team\.sync import publish\n"
    r"\n"
    r"            publish\(team_cfg\.account, snap\.hero_hole_cards\)\n"
)
main_txt, removed = old_publish.subn("\n", main_txt, count=1)
MAIN.write_text(main_txt, encoding="utf-8")
print("old publish block removed:", removed)

(ROOT / "tests" / "test_team_peer_timeout.py").write_text(TEST, encoding="utf-8")
print("patched team_preflop, sync, main; test written")
