from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TP = ROOT / "src" / "decision" / "team_preflop.py"
SYNC = ROOT / "src" / "team" / "sync.py"
TEST = ROOT / "tests" / "test_team_peer_timeout.py"


def sub_once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{label}: expected 1 hit, got {n}")
    return text.replace(old, new)


s = SYNC.read_text(encoding="utf-8")
s = sub_once(
    s,
    'def clear(account: str) -> None:\n'
    '    """Drop hero\'s file at hand start so old cards never bleed in."""\n'
    "    if not account:\n"
    "        return\n"
    "    try:\n"
    '        (_DIR / f"{account}.json").unlink(missing_ok=True)\n'
    "    except OSError:\n"
    "        pass\n",
    'def clear(account: str) -> None:\n'
    '    """Mark the new hand with cards pending; never leave the file missing."""\n'
    "    if not account:\n"
    "        return\n"
    "    try:\n"
    '        _write(account, [])\n'
    "    except OSError:\n"
    "        pass\n",
    "clear placeholder",
)
s = sub_once(
    s,
    "def read_peer(account: str) -> list[str] | None:\n",
    'def read_peer_state(account: str) -> tuple[str, list[str] | None]:\n'
    '    """("absent"|"pending"|"ready", cards). Pending = dealt, cards not parsed."""\n'
    "    if not account:\n"
    '        return "absent", None\n'
    '    path = _DIR / f"{account}.json"\n'
    "    if not path.is_file():\n"
    '        return "absent", None\n'
    "    try:\n"
    '        data = json.loads(path.read_text(encoding="utf-8"))\n'
    "    except (OSError, ValueError):\n"
    '        return "pending", None\n'
    "    try:\n"
    '        if time.time() - float(data.get("ts", 0.0)) > MAX_AGE_S:\n'
    '            return "absent", None\n'
    "    except (TypeError, ValueError):\n"
    '        return "absent", None\n'
    '    cards = data.get("cards")\n'
    "    if not isinstance(cards, list) or len(cards) < 2:\n"
    '        return "pending", None\n'
    '    return "ready", [str(c) for c in cards[:2]]\n'
    "\n"
    "\n"
    "def read_peer(account: str) -> list[str] | None:\n",
    "read_peer_state",
)
s = sub_once(
    s,
    "        path = _DIR / f\"{account}.json\"\n"
    "        tmp = path.with_suffix(\".tmp\")\n"
    "        tmp.write_text(\n"
    "            json.dumps({\"ts\": time.time(), \"cards\": [str(c) for c in cards[:2]]}),\n"
    "            encoding=\"utf-8\",\n"
    "        )\n"
    "        os.replace(tmp, path)\n",
    "        _write(account, [str(c) for c in cards[:2]])\n",
    "publish uses _write",
)
s = sub_once(
    s,
    "def publish(account: str, cards: list[str]) -> None:\n",
    "def _write(account: str, cards: list[str]) -> None:\n"
    "    \"\"\"Atomic write; an empty list means dealt with cards still unknown.\"\"\"\n"
    "    path = _DIR / f\"{account}.json\"\n"
    "    tmp = path.with_suffix(\".tmp\")\n"
    "    tmp.write_text(\n"
    "        json.dumps({\"ts\": time.time(), \"cards\": cards}),\n"
    "        encoding=\"utf-8\",\n"
    "    )\n"
    "    os.replace(tmp, path)\n"
    "\n"
    "\n"
    "def publish(account: str, cards: list[str]) -> None:\n",
    "_write helper",
)
SYNC.write_text(s, encoding="utf-8")

t = TP.read_text(encoding="utf-8")
t = sub_once(t, "_WAIT_PEER_S_TRASH = 0.4", "_WAIT_PEER_S_TRASH = 0.25", "trash budget")
t = sub_once(
    t,
    "    if peer is None:\n"
    "        from src.team.sync import read_peer\n"
    "\n"
    "        peer = read_peer(team.partner_username)\n"
    "    if peer is None and is_preflop_spot(snapshot):\n"
    "        # No partner in the hand means no peer file is coming: act now.\n"
    "        early = _partner_seat(snapshot, team)\n"
    "        if early is None or early.folded:\n"
    "            return _fallback(snapshot, fallback, \"team_peer_no_partner\")\n",
    "    if peer is None:\n"
    "        from src.team.sync import read_peer_state\n"
    "\n"
    "        state, cards = read_peer_state(team.partner_username)\n"
    "        peer = cards\n"
    "    else:\n"
    "        state = \"ready\"\n"
    "    if peer is None and is_preflop_spot(snapshot):\n"
    "        # No file and no partner seat both mean nothing is coming: act now.\n"
    "        early = _partner_seat(snapshot, team)\n"
    "        if early is None or early.folded or state == \"absent\":\n"
    "            return _fallback(snapshot, fallback, \"team_peer_no_partner\")\n",
    "state read",
)
TP.write_text(t, encoding="utf-8")

TEST.write_text('''import sys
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
    clock["t"] += 2.0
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


def test_pending_flicker_does_not_reset_the_budget(monkeypatch):
    clock = _clock(monkeypatch)
    snap = _snap(["7d", "2c"])
    assert decide_team_preflop(snap, team=_team()).reason == "team_wait_peer"
    clock["t"] += 0.05
    assert decide_team_preflop(snap, team=_team(), peer=["Ah", "Ad"]).kind != ActionKind.NONE
    clock["t"] += tp._WAIT_PEER_S_TRASH + 0.05
    action = decide_team_preflop(snap, team=_team())
    assert action.kind != ActionKind.NONE
    assert action.reason.startswith("team_peer_timeout")


def test_trash_budget_is_short():
    assert tp._WAIT_PEER_S_TRASH <= 0.3
''', encoding="utf-8")
print("placeholder writes, pending/absent split, trash budget 0.25, tests rewritten")
