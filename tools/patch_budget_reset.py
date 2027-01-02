from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TP = ROOT / "src" / "decision" / "team_preflop.py"
MAIN = ROOT / "src" / "main.py"
TEST = ROOT / "tests" / "test_team_peer_timeout.py"


def sub_once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{label}: expected 1 hit, got {n}")
    return text.replace(old, new)


t = TP.read_text(encoding="utf-8")
t = sub_once(
    t,
    "_wait_since: dict[tuple[str, str], float] = {}\n",
    "_wait_since: dict[str, float] = {}\n",
    "wait dict type",
)
t = sub_once(
    t,
    "def decide_team_preflop(\n"
    "    snapshot: HandSnapshot,\n"
    "    *,\n"
    "    team: TeamConfig,\n"
    "    fallback: Fallback = None,\n"
    "    peer: list[str] | None = None,\n"
    ") -> Action:\n",
    "def decide_team_preflop(\n"
    "    snapshot: HandSnapshot,\n"
    "    *,\n"
    "    team: TeamConfig,\n"
    "    fallback: Fallback = None,\n"
    "    peer: list[str] | None = None,\n"
    ") -> Action:\n"
    "    \"\"\"Wrapper: the peer budget is per account and only clears on an action.\"\"\"\n"
    "    action = _decide_team_preflop_inner(\n"
    "        snapshot, team=team, fallback=fallback, peer=peer\n"
    "    )\n"
    "    if action.kind != ActionKind.NONE:\n"
    "        _wait_since.pop(team.account, None)\n"
    "    return action\n"
    "\n"
    "\n"
    "def _decide_team_preflop_inner(\n"
    "    snapshot: HandSnapshot,\n"
    "    *,\n"
    "    team: TeamConfig,\n"
    "    fallback: Fallback = None,\n"
    "    peer: list[str] | None = None,\n"
    ") -> Action:\n",
    "wrapper",
)
t = sub_once(
    t,
    "        key = (team.account, hole_cards_key(snapshot.hero_hole_cards) or \"\")\n",
    "        key = team.account\n",
    "budget key",
)
TP.write_text(t, encoding="utf-8")

m = MAIN.read_text(encoding="utf-8")
m = sub_once(
    m,
    "            if action.reason != _wait_reason:\n"
    "                _wait_reason = action.reason\n"
    "                _wait_since = now\n"
    "                _wait_printed = 0.0\n",
    "            if action.reason != _wait_reason:\n"
    "                _wait_reason = action.reason\n"
    "                if _wait_since is None:\n"
    "                    _wait_since = now\n"
    "                _wait_printed = 0.0\n",
    "no reset on reason change",
)
m = sub_once(
    m,
    "        _wait_reason = None\n",
    "        _wait_reason = None\n"
    "        _wait_since = None\n",
    "clear on action",
)
MAIN.write_text(m, encoding="utf-8")

p = TEST.read_text(encoding="utf-8")
old_test = (
    "def test_pending_flicker_does_not_reset_the_budget(monkeypatch):\n"
    "    clock = _clock(monkeypatch)\n"
    "    snap = _snap([\"7d\", \"2c\"])\n"
    "    assert decide_team_preflop(snap, team=_team()).reason == \"team_wait_peer\"\n"
    "    clock[\"t\"] += 0.05\n"
    "    assert decide_team_preflop(snap, team=_team(), peer=[\"Ah\", \"Ad\"]).kind != ActionKind.NONE\n"
    "    clock[\"t\"] += tp._WAIT_PEER_S_TRASH + 0.05\n"
    "    action = decide_team_preflop(snap, team=_team())\n"
    "    assert action.kind != ActionKind.NONE\n"
    "    assert action.reason.startswith(\"team_peer_timeout\")\n"
)
new_test = (
    "def test_action_clears_the_budget(monkeypatch):\n"
    "    clock = _clock(monkeypatch)\n"
    "    snap = _snap([\"7d\", \"2c\"])\n"
    "    assert decide_team_preflop(snap, team=_team()).reason == \"team_wait_peer\"\n"
    "    clock[\"t\"] += 0.05\n"
    "    assert decide_team_preflop(snap, team=_team(), peer=[\"Ah\", \"Ad\"]).kind != ActionKind.NONE\n"
    "    clock[\"t\"] += 0.05\n"
    "    assert decide_team_preflop(snap, team=_team()).kind == ActionKind.NONE\n"
    "    clock[\"t\"] += tp._WAIT_PEER_S_TRASH + 0.05\n"
    "    assert decide_team_preflop(snap, team=_team()).reason.startswith(\"team_peer_timeout\")\n"
)
if old_test in p:
    p = p.replace(old_test, new_test)
    print("flicker test replaced")
else:
    print("flicker test not found - left as is")
TEST.write_text(p, encoding="utf-8")
print("budget now per account, cleared only on an action")
