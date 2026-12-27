from src.decision.action import Action, ActionKind
from src.decision.team_preflop import TeamConfig, decide_team_preflop
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot

HERO = "1"
PARTNER = "5"  # offset 4 from hero
THIRD = "3"


def _stub(snap: HandSnapshot) -> Action:
    return Action(ActionKind.FOLD, "stub_normal")


def _cfg(account: str, **kw) -> TeamConfig:
    other = "johnbowerisanit" if account == "bobbymack" else "bobbymack"
    base = dict(account=account, hero_username=account, partner_username=other)
    base.update(kw)
    return TeamConfig(**base)


def _snap(
    *,
    hero_cards=("Ah", "Ad"),
    hero_bet=0.0,
    partner_bet=0.0,
    third_bet=0.0,
    partner_folded=False,
    hero_name="johnbowerisanit",
    partner_name="bobbymack",
    partner_anchor=PARTNER,
    check_call_mode="call",
    labels=("FOLD", "CALL", "RAISE"),
    pot=3.0,
    **kw,
):
    seats = {
        "2": SeatSnapshot(anchor="2", occupied=True, stack=100.0, street_bet=1.0, name="sb"),
        THIRD: SeatSnapshot(anchor=THIRD, occupied=True, stack=100.0, street_bet=third_bet, name="third"),
        "4": SeatSnapshot(anchor="4", occupied=True, stack=100.0, name="empty4"),
        HERO: SeatSnapshot(
            anchor=HERO, occupied=True, stack=100.0, street_bet=hero_bet,
            is_hero=True, name=hero_name,
        ),
        partner_anchor: SeatSnapshot(
            anchor=partner_anchor, occupied=True, stack=100.0,
            street_bet=partner_bet, folded=partner_folded, name=partner_name,
        ),
        "7": SeatSnapshot(anchor="7", occupied=True, stack=100.0, street_bet=2.0, name="bb"),
    }
    base = dict(
        street="preflop", board_card_count=0, pot=pot, hero_to_act=True,
        action_labels=list(labels), check_call_mode=check_call_mode,
        hero_hole_cards=list(hero_cards), seats=seats, occupied_seat_count=6,
    )
    base.update(kw)
    return HandSnapshot(**base)


def test_premium_limps_when_first():
    act = decide_team_preflop(_snap(), team=_cfg("johnbowerisanit"), fallback=_stub)
    assert act.kind == ActionKind.CALL
    assert act.reason.endswith("_limp_call")


def test_premium_checks_in_bb():
    act = decide_team_preflop(
        _snap(hero_bet=2.0, check_call_mode="check", labels=("FOLD", "CHECK", "RAISE")),
        team=_cfg("johnbowerisanit"), fallback=_stub,
    )
    assert act.kind == ActionKind.CHECK


def test_premium_three_bets_partner_open():
    act = decide_team_preflop(
        _snap(partner_bet=8.0, pot=11.0), team=_cfg("johnbowerisanit"), fallback=_stub
    )
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 75


def test_premium_falls_back_on_third_party_raise():
    act = decide_team_preflop(
        _snap(third_bet=8.0, pot=11.0), team=_cfg("johnbowerisanit"), fallback=_stub
    )
    assert act.kind == ActionKind.FOLD
    assert act.reason.startswith("team_third_party_raise|")


def test_premium_falls_back_without_qq_plus():
    act = decide_team_preflop(
        _snap(hero_cards=("Ah", "Kd")), team=_cfg("johnbowerisanit"), fallback=_stub
    )
    assert act.reason.startswith("team_aggressor")


def test_aggressor_opens_four_bb_over_limp():
    act = decide_team_preflop(
        _snap(hero_cards=("7c", "2d"), partner_bet=2.0),
        team=_cfg("bobbymack"), fallback=_stub,
    )
    assert act.kind == ActionKind.RAISE
    assert act.raise_to_bb == 4.0


def test_aggressor_folds_to_partner_three_bet():
    act = decide_team_preflop(
        _snap(hero_cards=("7c", "2d"), hero_bet=8.0, partner_bet=26.0, pot=30.0),
        team=_cfg("bobbymack"), fallback=_stub,
    )
    assert act.kind == ActionKind.FOLD
    assert act.reason.endswith("_fold_to_3bet")


def test_aggressor_squeezes_over_third_party_raise():
    act = decide_team_preflop(
        _snap(hero_cards=("7c", "2d"), partner_bet=2.0, third_bet=8.0, pot=11.0),
        team=_cfg("bobbymack"), fallback=_stub,
    )
    assert act.kind == ActionKind.RAISE
    assert act.raise_pot_percent == 50


def test_bobbymack_limps_with_aces():
    act = decide_team_preflop(
        _snap(hero_cards=("Ah", "Ad")), team=_cfg("bobbymack"), fallback=_stub
    )
    assert act.kind == ActionKind.CALL
    assert act.reason.endswith("_limp_call")


def test_bobbymack_opens_trash():
    act = decide_team_preflop(
        _snap(hero_cards=("7c", "2d")), team=_cfg("bobbymack"), fallback=_stub
    )
    assert act.raise_to_bb == 4.0


def test_second_premium_becomes_aggressor_over_limp():
    """Both dealt QQ+: the one acting second raises instead of limping."""
    act = decide_team_preflop(
        _snap(hero_cards=("Kh", "Kd"), partner_bet=2.0),
        team=_cfg("johnbowerisanit"), fallback=_stub,
    )
    assert act.kind == ActionKind.RAISE
    assert act.raise_to_bb == 4.0


def test_premium_that_already_raised_hands_off():
    act = decide_team_preflop(
        _snap(hero_cards=("Ah", "Ad"), hero_bet=8.0, partner_bet=26.0, pot=30.0),
        team=_cfg("bobbymack"), fallback=_stub,
    )
    assert act.reason.startswith("team_premium_already_raised|")


def test_partner_at_wrong_offset_falls_back():
    act = decide_team_preflop(
        _snap(partner_anchor="4"), team=_cfg("johnbowerisanit"), fallback=_stub
    )
    assert act.reason.startswith("team_no_partner|")


def test_name_mismatch_at_offset_falls_back():
    act = decide_team_preflop(
        _snap(partner_name="someoneelse"), team=_cfg("johnbowerisanit"), fallback=_stub
    )
    assert act.reason.startswith("team_no_partner|")


def test_partner_folded_falls_back():
    act = decide_team_preflop(
        _snap(partner_folded=True), team=_cfg("johnbowerisanit"), fallback=_stub
    )
    assert act.reason.startswith("team_partner_folded|")


def test_hero_name_mismatch_falls_back():
    act = decide_team_preflop(
        _snap(hero_name="other"), team=_cfg("johnbowerisanit"), fallback=_stub
    )
    assert act.reason.startswith("team_hero_name_mismatch|")


def test_postflop_delegates():
    act = decide_team_preflop(
        _snap(
            street="flop", board_card_count=3, board_cards=["Kh", "7d", "2c"],
            confidence={"board_cards_dom": 1.0},
        ),
        team=_cfg("johnbowerisanit"), fallback=_stub,
    )
    assert act.reason.startswith("team_postflop|")