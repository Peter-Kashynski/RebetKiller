import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TP = ROOT / "src" / "decision" / "team_preflop.py"
SYNC = ROOT / "src" / "team" / "sync.py"
MAIN = ROOT / "src" / "main.py"
TEST = ROOT / "tests" / "test_team_peer_timeout.py"


def sub_once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{label}: expected 1 hit, got {n}")
    return text.replace(old, new)


s = SYNC.read_text(encoding="utf-8")
s = sub_once(
    s,
    "        (_DIR / f\"{account}.json\").write_text(\n"
    "            json.dumps({\"ts\": time.time(), \"cards\": [str(c) for c in cards[:2]]}),\n"
    "            encoding=\"utf-8\",\n"
    "        )\n",
    "        path = _DIR / f\"{account}.json\"\n"
    "        tmp = path.with_suffix(\".tmp\")\n"
    "        tmp.write_text(\n"
    "            json.dumps({\"ts\": time.time(), \"cards\": [str(c) for c in cards[:2]]}),\n"
    "            encoding=\"utf-8\",\n"
    "        )\n"
    "        os.replace(tmp, path)\n",
    "atomic publish",
)
s = sub_once(s, "import json\n", "import json\nimport os\n", "os import")
SYNC.write_text(s, encoding="utf-8")

t = TP.read_text(encoding="utf-8")
t = sub_once(
    t,
    "    if peer is not None:\n"
    "        for stale in [k for k in _wait_since if k[0] == team.account]:\n"
    "            _wait_since.pop(stale, None)\n",
    "    # No clearing on sight: a flickering peer file must not restart the budget.\n"
    "    # The key is per hole cards, so a new hand starts a fresh one anyway.\n",
    "sticky budget",
)
TP.write_text(t, encoding="utf-8")

m = MAIN.read_text(encoding="utf-8")
m = sub_once(
    m,
    "        if action_key == last_action_key:\n            return\n",
    "        if action_key == last_action_key:\n"
    "            global _wait_reason, _wait_since, _wait_printed\n"
    "            now = time.monotonic()\n"
    "            tag = f\"dedupe:{action_key}\"\n"
    "            if _wait_reason != tag:\n"
    "                _wait_reason = tag\n"
    "                _wait_since = now\n"
    "                _wait_printed = 0.0\n"
    "            held = now - (_wait_since if _wait_since is not None else now)\n"
    "            if not watch and now - _wait_printed >= 1.0:\n"
    "                _wait_printed = now\n"
    "                print(f\"… ready but not clicking: {action.reason} ({held:.1f}s)\")\n"
    "            return\n",
    "dedupe print",
)
MAIN.write_text(m, encoding="utf-8")

extra = '''


def test_peer_flicker_does_not_reset_the_budget(monkeypatch):
    clock = _clock(monkeypatch)
    snap = _snap(["7d", "2c"])
    assert decide_team_preflop(snap, team=_team()).reason == "team_wait_peer"
    clock["t"] += 0.25
    assert decide_team_preflop(snap, team=_team(), peer=["Ah", "Ad"]).kind != ActionKind.NONE
    clock["t"] += 0.2
    action = decide_team_preflop(snap, team=_team())
    assert action.kind != ActionKind.NONE
    assert action.reason.startswith("team_peer_timeout")
'''
p = TEST.read_text(encoding="utf-8")
if "test_peer_flicker_does_not_reset" not in p:
    TEST.write_text(p.rstrip("\n") + extra, encoding="utf-8")
print("atomic publish, sticky budget, dedupe hold now prints")
