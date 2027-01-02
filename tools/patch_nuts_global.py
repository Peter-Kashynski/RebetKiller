from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PA = ROOT / "src" / "decision" / "pairs_ak_strategy.py"
TEST = ROOT / "tests" / "test_nut_straight_never_folds.py"


def sub_once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{label}: expected 1 hit, got {n}")
    return text.replace(old, new)


t = PA.read_text(encoding="utf-8")

guard = '''def _hero_nut_flush(hole: list[str], board: list[str]) -> bool:
    """Hero holds the ace of a suit with three or more of it on the board."""
    suits = [c.strip()[-1:].lower() for c in board if c and len(c.strip()) >= 2]
    for suit in set(suits):
        if suits.count(suit) < 3:
            continue
        mine = [c for c in hole if c.strip()[-1:].lower() == suit]
        if len(mine) == 2 and any(c.strip().lower().startswith("a") for c in mine):
            return True
    return False


def _decide_hero_nuts(snapshot: HandSnapshot) -> Action | None:
    """Never fold the nuts: nut straight or nut flush on an unpaired board."""
    if snapshot.street not in ("turn", "river"):
        return None
    hole, board = snapshot.hero_hole_cards, snapshot.board_cards
    if len(hole) < 2 or len(board) < 4:
        return None
    from src.poker.hand_eval import hero_nut_straight

    if board_has_paired_rank(board):
        return None
    unbeatable = False
    if hero_nut_straight(hole_cards=hole, board_cards=board) and not _flush_possible_on_board(board):
        unbeatable = True
    if _hero_nut_flush(hole, board):
        unbeatable = True
    if not unbeatable:
        return None
    if _facing_bet(snapshot):
        return Action(ActionKind.CALL, "hero_nuts_call")
    if _can_check(snapshot):
        return Action(ActionKind.CHECK, "hero_nuts_check")
    return Action(ActionKind.CALL, "hero_nuts_call")


def decide_pairs_ak_strategy(snapshot: HandSnapshot) -> Action:
'''

t = sub_once(
    t,
    "def decide_pairs_ak_strategy(snapshot: HandSnapshot) -> Action:\n",
    guard,
    "guard insert",
)

t = sub_once(
    t,
    "def _decide_pairs_ak_strategy(snapshot: HandSnapshot) -> Action:\n",
    "def _decide_pairs_ak_strategy(snapshot: HandSnapshot) -> Action:\n"
    "    nuts = _decide_hero_nuts(snapshot)\n"
    "    if nuts is not None:\n"
    "        return nuts\n",
    "dispatcher guard",
)
PA.write_text(t, encoding="utf-8")

TEST.write_text('''import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.decision.action import ActionKind
from src.decision.pairs_ak_strategy import _decide_hero_nuts
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def _snap(hole, board, *, to_call=17.72, pot=35.72):
    seats = {
        "2": SeatSnapshot(anchor="2", occupied=True, stack=100.0, street_bet=0.0, is_hero=True),
        "5": SeatSnapshot(anchor="5", occupied=True, stack=100.0, street_bet=22.22, is_hero=False),
    }
    return HandSnapshot(
        street="river",
        board_card_count=len(board),
        pot=pot,
        to_call=to_call,
        opponent_bet=22.22,
        hero_to_act=True,
        action_labels=["FOLD", "CALL", "RAISE"],
        check_call_mode="call",
        hero_hole_cards=list(hole),
        board_cards=list(board),
        seats=seats,
        occupied_seat_count=2,
    )


def test_nut_straight_is_never_folded():
    action = _decide_hero_nuts(_snap(["Qd", "Kd"], ["8s", "Qc", "Jh", "10c", "Ad"]))
    assert action is not None
    assert action.kind == ActionKind.CALL
    assert action.reason == "hero_nuts_call"


def test_nut_flush_is_never_folded():
    action = _decide_hero_nuts(_snap(["Ad", "Kd"], ["2d", "7d", "9d", "Qc", "3s"]))
    assert action is not None
    assert action.kind == ActionKind.CALL


def test_paired_board_is_left_to_the_normal_rules():
    assert _decide_hero_nuts(_snap(["Qd", "Kd"], ["8s", "Qc", "Jh", "10c", "Qh"])) is None


def test_flush_board_blocks_the_straight_nuts():
    assert _decide_hero_nuts(_snap(["Qd", "Kd"], ["8c", "Qc", "Jh", "10c", "Ad"])) is None
''', encoding="utf-8")
print("global nuts guard added at the dispatcher")
