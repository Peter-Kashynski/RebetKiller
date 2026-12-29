from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "decision" / "team_preflop.py"
TESTS = ROOT / "tests" / "test_team_preflop.py"


def sub(text, old, new):
    assert text.count(old) == 1, f"anchor miss ({text.count(old)}): {old[:60]}"
    return text.replace(old, new)


helpers = '''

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
'''

OLD_ACTED = '''    from src.poker.position_8max import hero_is_big_blind_preflop

    if hero_is_big_blind_preflop(snapshot, None):'''
NEW_ACTED = '''    from src.poker.position_8max import hero_is_big_blind_preflop

    if _partner_is_big_blind(snapshot, partner, bb):
        return "hero"
    if hero_is_big_blind_preflop(snapshot, None):'''

OLD_ROLE = '''    if raiser is None:
        if _partner_at_bb(partner, bb) and not both_premium:
            return "aggressor", "team_aggressor_partner_limped"
        return "premium", ("team_premium" if premium_hand else "team_premium_stronger")'''
NEW_ROLE = '''    if raiser is None:
        # The partner's own BB post is not a limp: nobody has voluntarily acted
        # in front of the premium, so limp and re-raise instead of opening.
        partner_limped = _partner_at_bb(partner, bb) and not _partner_is_big_blind(
            snapshot, partner, bb
        )
        if partner_limped and not both_premium:
            return "aggressor", "team_aggressor_partner_limped"
        return "premium", ("team_premium" if premium_hand else "team_premium_stronger")'''

NEW_TESTS = '''

def test_premium_utg_limps_when_partner_holds_bb():
    """Premium UTG vs partner on the BB: the post is not a limp, so trap."""
    act = decide_team_preflop(
        _snap(partner_anchor="3", partner_bet=2.0),
        team=_cfg(), fallback=_stub, peer=["Ac", "Qd"],
    )
    assert act.kind == ActionKind.CALL
    assert act.reason == "team_premium_limp_call"


def test_premium_utg_three_bets_partner_bb_raise():
    act = decide_team_preflop(
        _snap(partner_anchor="3", hero_bet=2.0, partner_bet=8.0, pot=11.0, to_call=6.0),
        team=_cfg(), fallback=_stub, peer=["Ac", "Qd"],
    )
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 75


def test_premium_raises_partner_limp_outside_blinds():
    """Partner limps from a non-blind seat: hero still takes the aggressor role."""
    act = decide_team_preflop(
        _snap(partner_bet=2.0), team=_cfg(), fallback=_stub, peer=["Ac", "Qd"],
    )
    assert act.kind == ActionKind.RAISE
    assert act.reason.endswith("_open_4bb")
'''


def main() -> None:
    src = SRC.read_text(encoding="utf-8")
    anchor = '''def _partner_at_bb(partner: SeatSnapshot, bb: float) -> bool:
    return abs((partner.street_bet or 0.0) - bb) <= 0.03
'''
    src = sub(src, anchor, anchor + helpers)
    src = sub(src, OLD_ACTED, NEW_ACTED)
    src = sub(src, OLD_ROLE, NEW_ROLE)
    SRC.write_text(src, encoding="utf-8")

    tests = TESTS.read_text(encoding="utf-8")
    TESTS.write_text(tests.rstrip() + "\n" + NEW_TESTS, encoding="utf-8")
    print("patched", SRC)
    print("patched", TESTS)


if __name__ == "__main__":
    main()
