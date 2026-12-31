from src.decision.action import Action, ActionKind
from src.decision.team_preflop import TeamConfig, decide_team_preflop
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def _stub(snap: HandSnapshot) -> Action:
    return Action(ActionKind.FOLD, "stub_normal")


def _cfg() -> TeamConfig:
    return TeamConfig(account="bobbymack", hero_username="bobbymack", partner_username="johnbowerisanit")


def _snap(*, hero_cards=("Ah", "Ad"), third_stack: float) -> HandSnapshot:
    seats = {
        "1": SeatSnapshot(anchor="1", occupied=True, stack=100.0, is_hero=True, name="bobbymack"),
        "2": SeatSnapshot(anchor="2", occupied=True, stack=10.0, street_bet=1.0, name="sb"),
        "3": SeatSnapshot(anchor="3", occupied=True, stack=third_stack, street_bet=8.0, name="caller"),
        "5": SeatSnapshot(anchor="5", occupied=True, stack=100.0, street_bet=24.0, name="johnbowerisanit"),
        "7": SeatSnapshot(anchor="7", occupied=True, stack=10.0, street_bet=2.0, name="bb"),
    }
    return HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=20.0,
        to_call=24.0,
        hero_to_act=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=list(hero_cards),
        seats=seats,
        occupied_seat_count=5,
    )


def test_aa_shallow_caller_reraises_half():
    act = decide_team_preflop(_snap(third_stack=50.0), team=_cfg(), fallback=_stub, peer=["7c", "2d"])
    assert act.raise_pot_percent == 50
    assert act.reason == "team_premium_3bet_4bet_50"


def test_aa_deep_caller_keeps_three_quarter():
    act = decide_team_preflop(_snap(third_stack=500.0), team=_cfg(), fallback=_stub, peer=["7c", "2d"])
    assert act.raise_pot_percent == 75


def test_kk_shallow_caller_stays_three_quarter():
    act = decide_team_preflop(_snap(hero_cards=("Kh", "Kd"), third_stack=50.0), team=_cfg(), fallback=_stub, peer=["7c", "2d"])
    assert act.raise_pot_percent == 75
