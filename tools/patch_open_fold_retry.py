from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TP = ROOT / "src" / "decision" / "team_preflop.py"
TEST = ROOT / "tests" / "test_team_peer_timeout.py"


def sub_once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{label}: expected 1 hit, got {n}")
    return text.replace(old, new)


t = TP.read_text(encoding="utf-8")
if "_WAIT_PEER_S_TRASH = 1.0" in t:
    t = t.replace("_WAIT_PEER_S_TRASH = 1.0", "_WAIT_PEER_S_TRASH = 0.4")
    print("trash budget 1.0 -> 0.4")
else:
    print("trash budget already short")

if "team_peer_no_partner" not in t:
    t = sub_once(
        t,
        "    if peer is None and is_preflop_spot(snapshot):\n"
        "        key = (team.account, hole_cards_key(snapshot.hero_hole_cards) or \"\")\n",
        "    if peer is None and is_preflop_spot(snapshot):\n"
        "        # No partner in the hand means no peer file is coming: act now.\n"
        "        early = _partner_seat(snapshot, team)\n"
        "        if early is None or early.folded:\n"
        "            return _fallback(snapshot, fallback, \"team_peer_no_partner\")\n"
        "        key = (team.account, hole_cards_key(snapshot.hero_hole_cards) or \"\")\n",
        "early partner check",
    )
    print("early partner check added")
else:
    print("early partner check already present")
TP.write_text(t, encoding="utf-8")

p = TEST.read_text(encoding="utf-8")
p = sub_once(
    p,
    "    clock[\"t\"] += 0.25\n"
    "    assert decide_team_preflop(snap, team=_team(), peer=[\"Ah\", \"Ad\"]).kind != ActionKind.NONE\n"
    "    clock[\"t\"] += 0.2\n",
    "    clock[\"t\"] += 0.1\n"
    "    assert decide_team_preflop(snap, team=_team(), peer=[\"Ah\", \"Ad\"]).kind != ActionKind.NONE\n"
    "    clock[\"t\"] += tp._WAIT_PEER_S_TRASH + 0.05\n",
    "flicker test timing",
)

extra = '''


def test_trash_budget_is_short():
    assert tp._WAIT_PEER_S_TRASH <= 0.5


def test_folded_partner_never_waits(monkeypatch):
    tp._wait_since.clear()
    monkeypatch.setattr(sync, "read_peer", lambda account: None)
    snap = _snap(["7d", "2c"])
    snap.seats["5"] = SeatSnapshot(
        anchor="5", occupied=True, folded=True, stack=100.0, is_hero=False, name="partner"
    )
    action = decide_team_preflop(snap, team=_team())
    assert action.kind != ActionKind.NONE
    assert action.reason.startswith("team_peer_no_partner")
'''
if "test_folded_partner_never_waits" not in p:
    p = p.rstrip("\n") + extra
TEST.write_text(p, encoding="utf-8")
print("tests complete")
