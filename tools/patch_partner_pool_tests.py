import pathlib
p = pathlib.Path("tests/test_team_preflop.py")
s = p.read_text(encoding="utf-8")

old = "from src.decision.team_preflop import TeamConfig, decide_team_preflop\n"
new = "from src.decision.pairs_ak_strategy import decide_pairs_ak_strategy\nfrom src.decision.team_preflop import TeamConfig, decide_team_preflop\n"
print("import", s.count(old)); assert s.count(old) == 1
s = s.replace(old, new)

old = '''def _snap(*, hero_cards=("Ah", "Ad"), hero_bet=0.0, partner_bet=0.0, third_bet=0.0,
          partner_folded=False, partner_anchor=PARTNER, partner_name="johnbowerisanit",
          to_call=2.0, pot=3.0, stack=100.0, labels=("FOLD", "CALL", "RAISE"),
          check_call_mode="call", **kw):
    seats = {
        "2": SeatSnapshot(anchor="2", occupied=True, stack=stack, street_bet=1.0, name="sb"),
        THIRD: SeatSnapshot(anchor=THIRD, occupied=True, stack=stack, street_bet=third_bet, name="third"),
        "4": SeatSnapshot(anchor="4", occupied=True, stack=stack, name="empty4"),
        HERO: SeatSnapshot(anchor=HERO, occupied=True, stack=stack, street_bet=hero_bet,
                           is_hero=True, name="bobbymack"),
        partner_anchor: SeatSnapshot(anchor=partner_anchor, occupied=True, stack=stack,
                                     street_bet=partner_bet, folded=partner_folded,
                                     name=partner_name),
        "7": SeatSnapshot(anchor="7", occupied=True, stack=stack, street_bet=2.0, name="bb"),
    }
'''
new = '''def _snap(*, hero_cards=("Ah", "Ad"), hero_bet=0.0, partner_bet=0.0, third_bet=0.0,
          partner_folded=False, partner_anchor=PARTNER, partner_name="johnbowerisanit",
          to_call=2.0, pot=3.0, stack=100.0, third_stack=None, fold_others=False,
          labels=("FOLD", "CALL", "RAISE"),
          check_call_mode="call", **kw):
    third_st = stack if third_stack is None else third_stack
    seats = {
        "2": SeatSnapshot(anchor="2", occupied=True, stack=stack, street_bet=1.0,
                          folded=fold_others, name="sb"),
        THIRD: SeatSnapshot(anchor=THIRD, occupied=True, stack=third_st,
                            street_bet=third_bet, folded=fold_others, name="third"),
        "4": SeatSnapshot(anchor="4", occupied=True, stack=stack, folded=fold_others, name="empty4"),
        HERO: SeatSnapshot(anchor=HERO, occupied=True, stack=stack, street_bet=hero_bet,
                           is_hero=True, name="bobbymack"),
        partner_anchor: SeatSnapshot(anchor=partner_anchor, occupied=True, stack=stack,
                                     street_bet=partner_bet, folded=partner_folded,
                                     name=partner_name),
        "7": SeatSnapshot(anchor="7", occupied=True, stack=stack, street_bet=2.0,
                          folded=fold_others, name="bb"),
    }
'''
print("snap", s.count(old)); assert s.count(old) == 1
s = s.replace(old, new)

tests = '''

def test_partner_stack_excluded_from_implied_odds():
    act = decide_team_preflop(
        _snap(hero_cards=("3d", "3h"), street="turn", board_card_count=4,
              board_cards=["Jh", "8c", "5h", "6h"], to_call=3.0, pot=10.0,
              third_bet=3.0, third_stack=30.0, fold_others=True),
        team=_cfg(), fallback=decide_pairs_ak_strategy, peer=["7c", "2d"],
    )
    assert act.kind == ActionKind.FOLD
    assert act.reason.endswith("_fold_set_odds")


def test_partner_blocking_set_outs_folds():
    act = decide_team_preflop(
        _snap(hero_cards=("3d", "3h"), street="turn", board_card_count=4,
              board_cards=["Jh", "8c", "5h", "6h"], to_call=3.0, pot=10.0,
              third_bet=3.0, third_stack=70.0, fold_others=True),
        team=_cfg(), fallback=decide_pairs_ak_strategy, peer=["3s", "7d"],
    )
    assert act.reason == "team_set_odds_blocked_33"
'''
s = s.rstrip("\n") + "\n" + tests
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
