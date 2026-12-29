import pathlib
p = pathlib.Path("src/decision/team_preflop.py")
s = p.read_text(encoding="utf-8")
old = '    if partner.folded and peer is None:\n        return _fallback(snapshot, fallback, "team_partner_folded")\n'
new = '    if partner.folded:\n        return _fallback(snapshot, fallback, "team_partner_folded")\n'
assert s.count(old) == 1, s.count(old)
p.write_text(s.replace(old, new), encoding="utf-8", newline="\n")

p = pathlib.Path("tests/test_team_preflop.py")
s = p.read_text(encoding="utf-8")
old = '''def test_no_partner_falls_back():
    act = decide_team_preflop(
        _snap(partner_anchor="4", partner_name="stranger"),
        team=_cfg(), fallback=_stub, peer=["7c", "2d"],
    )
    assert act.reason.startswith("team_no_partner|")
'''
new = '''def test_no_partner_plays_cards_when_peer_known():
    act = decide_team_preflop(
        _snap(partner_anchor="4", partner_name="stranger"),
        team=_cfg(), fallback=_stub, peer=["7c", "2d"],
    )
    assert act.kind == ActionKind.CALL
    assert act.reason.startswith("team_premium")


def test_no_partner_no_peer_falls_back():
    act = decide_team_preflop(
        _snap(partner_anchor="4", partner_name="stranger"),
        team=_cfg(partner_username="nobody_xyz"), fallback=_stub, peer=None,
    )
    assert act.reason.startswith("team_no_partner|")


def test_folded_partner_is_still_found():
    act = decide_team_preflop(
        _snap(partner_folded=True), team=_cfg(), fallback=_stub, peer=["Ah", "Ad"],
    )
    assert act.reason.startswith("team_partner_folded|")
'''
assert s.count(old) == 1, s.count(old)
p.write_text(s.replace(old, new), encoding="utf-8", newline="\n")
print("ok")
