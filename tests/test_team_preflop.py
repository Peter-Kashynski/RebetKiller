from src.decision.action import Action, ActionKind
from src.decision.pairs_ak_strategy import decide_pairs_ak_strategy
from src.decision.team_preflop import TeamConfig, decide_team_preflop
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot

HERO = "1"
PARTNER = "5"
THIRD = "3"


def _stub(snap: HandSnapshot) -> Action:
    return Action(ActionKind.FOLD, "stub_normal")


def _cfg(account: str = "bobbymack", **kw) -> TeamConfig:
    other = "johnbowerisanit" if account == "bobbymack" else "bobbymack"
    base = dict(account=account, hero_username=account, partner_username=other)
    base.update(kw)
    return TeamConfig(**base)


def _snap(*, hero_cards=("Ah", "Ad"), hero_bet=0.0, partner_bet=0.0, third_bet=0.0,
          partner_folded=False, partner_anchor=PARTNER, partner_name="johnbowerisanit",
          to_call=2.0, pot=3.0, stack=100.0, third_stack=None, fold_others=False,
          labels=("FOLD", "CALL", "RAISE"),
          check_call_mode="call", **kw):
    third_st = stack if third_stack is None else third_stack
    seats = {
        "2": SeatSnapshot(anchor="2", occupied=True, stack=stack, street_bet=1.0,
                          folded=fold_others, name="sb"),
        THIRD: SeatSnapshot(anchor=THIRD, occupied=True, stack=third_st,
                            street_bet=third_bet, folded=False, name="third"),
        "4": SeatSnapshot(anchor="4", occupied=True, stack=stack, folded=fold_others, name="empty4"),
        HERO: SeatSnapshot(anchor=HERO, occupied=True, stack=stack, street_bet=hero_bet,
                           is_hero=True, name="bobbymack"),
        partner_anchor: SeatSnapshot(anchor=partner_anchor, occupied=True, stack=stack,
                                     street_bet=partner_bet, folded=partner_folded,
                                     name=partner_name),
        "7": SeatSnapshot(anchor="7", occupied=True, stack=stack, street_bet=2.0,
                          folded=fold_others, name="bb"),
    }
    base = dict(street="preflop", board_card_count=0, pot=pot, to_call=to_call,
                hero_to_act=True, action_labels=list(labels),
                check_call_mode=check_call_mode, hero_hole_cards=list(hero_cards),
                seats=seats, occupied_seat_count=6)
    base.update(kw)
    return HandSnapshot(**base)


def test_premium_limps_with_partner_on_trash():
    act = decide_team_preflop(_snap(), team=_cfg(), fallback=_stub, peer=["7c", "2d"])
    assert act.kind == ActionKind.CALL
    assert "limp" in act.reason


def test_no_premium_either_side_falls_back():
    act = decide_team_preflop(
        _snap(hero_cards=("7c", "2d")), team=_cfg(), fallback=_stub, peer=["8h", "3s"]
    )
    assert act.reason.startswith("team_no_premium|")


def test_both_premium_hero_first_opens():
    act = decide_team_preflop(_snap(), team=_cfg(), fallback=_stub, peer=["Kh", "Kd"])
    assert act.kind == ActionKind.RAISE
    assert act.reason == "team_aggressor_both_premium_open_4bb"


def test_both_premium_hero_second_limps():
    act = decide_team_preflop(
        _snap(partner_bet=2.0), team=_cfg(), fallback=_stub, peer=["Kh", "Kd"]
    )
    assert act.kind == ActionKind.CALL


def test_same_pair_folds():
    act = decide_team_preflop(
        _snap(hero_cards=("6h", "6d")), team=_cfg(), fallback=_stub, peer=["6c", "6s"]
    )
    assert act.reason == "team_same_pair_66"


def test_blocked_pair_folds_when_odds_short():
    act = decide_team_preflop(
        _snap(hero_cards=("3h", "3d"), to_call=20.0, pot=40.0, stack=20.0),
        team=_cfg(), fallback=_stub, peer=["Ac", "3s"],
    )
    assert act.reason == "team_pair_blocked_33"


def test_pair_without_blocker_falls_back():
    act = decide_team_preflop(
        _snap(hero_cards=("9h", "9d")), team=_cfg(), fallback=_stub, peer=["Kh", "Qd"]
    )
    assert act.reason.startswith("team_no_premium|")


def test_stranger_three_bb_open_folds():
    act = decide_team_preflop(
        _snap(hero_cards=("7c", "2d"), third_bet=6.0),
        team=_cfg(), fallback=_stub, peer=["Ah", "Ad"],
    )
    assert act.reason.endswith("_fold_to_open")


def test_stranger_small_open_squeezes():
    act = decide_team_preflop(
        _snap(hero_cards=("7c", "2d"), third_bet=3.0, pot=5.0),
        team=_cfg(), fallback=_stub, peer=["Ah", "Ad"],
    )
    assert act.raise_pot_percent == 50


def test_aggressor_folds_to_partner_raise():
    act = decide_team_preflop(
        _snap(hero_cards=("7c", "2d"), partner_bet=8.0),
        team=_cfg(), fallback=_stub, peer=["Ah", "Ad"],
    )
    assert act.reason.endswith("_fold_to_3bet")


def test_ak_calls_qq_three_bet():
    act = decide_team_preflop(
        _snap(hero_cards=("Ah", "Kd"), hero_bet=8.0, partner_bet=26.0, pot=30.0),
        team=_cfg(), fallback=_stub, peer=["Qh", "Qd"],
    )
    assert act.kind == ActionKind.CALL
    assert act.reason.endswith("_call_ak_vs_qq")


def test_aa_calls_four_bet():
    act = decide_team_preflop(
        _snap(hero_bet=8.0, third_bet=60.0, partner_bet=26.0, pot=80.0),
        team=_cfg(), fallback=_stub, peer=["Kh", "Kd"],
    )
    assert act.reason == "team_premium_4bet_call"


def test_ak_folds_to_four_bet():
    act = decide_team_preflop(
        _snap(hero_cards=("Ah", "Kd"), hero_bet=8.0, third_bet=60.0, partner_bet=26.0, pot=80.0),
        team=_cfg(), fallback=_stub, peer=["Qh", "Qd"],
    )
    assert act.reason == "team_premium_4bet_fold_ak"


def test_no_partner_plays_cards_when_peer_known():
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


def test_postflop_falls_back():
    act = decide_team_preflop(
        _snap(street="flop", board_card_count=3, board_cards=["Kh", "7d", "2c"],
              confidence={"board_cards_dom": 1.0}),
        team=_cfg(), fallback=_stub, peer=["Qh", "Qd"],
    )
    assert act.reason.startswith("team_postflop|")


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


def test_premium_flats_a_stranger_open():
    act = decide_team_preflop(
        _snap(third_bet=6.0), team=_cfg(), fallback=_stub, peer=["7c", "2d"],
    )
    assert act.kind == ActionKind.CALL
    assert act.reason == "team_premium_flat_open_call"


def test_non_premium_three_bets_the_premium_flat():
    act = decide_team_preflop(
        _snap(hero_cards=("7c", "2d"), third_bet=6.0, partner_bet=6.0),
        team=_cfg(), fallback=_stub, peer=["Ah", "Ad"],
    )
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 50


def test_non_premium_folds_to_the_premium_four_bet():
    act = decide_team_preflop(
        _snap(hero_cards=("7c", "2d"), third_bet=6.0, partner_bet=24.0),
        team=_cfg(), fallback=_stub, peer=["Ah", "Ad"],
    )
    assert act.kind == ActionKind.FOLD
