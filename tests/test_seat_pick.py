import random

from src.actuation.seat_pick import pick_seat, qualifying_target, seats_left_of
from src.dom.snapshot_from_dom import snapshot_from_dom
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot


def _snap(seats: dict[str, SeatSnapshot]) -> HandSnapshot:
    occupied = sum(1 for s in seats.values() if s.occupied)
    return HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=1.5,
        hero_to_act=False,
        action_labels=[],
        check_call_mode=None,
        seats=seats,
        occupied_seat_count=occupied,
    )


def _player(
    anchor: str,
    *,
    stack: float,
    hands_won: int,
    hands_played: int,
    name: str | None = None,
    street_bet: float | None = 1.0,
) -> SeatSnapshot:
    return SeatSnapshot(
        anchor=anchor,
        occupied=True,
        stack=stack,
        name=name or f"p{anchor}",
        hands_won=hands_won,
        hands_played=hands_played,
        street_bet=street_bet,
    )


def _open(anchor: str) -> SeatSnapshot:
    return SeatSnapshot(anchor=anchor, occupied=False)


def test_seats_left_of_wraps_clockwise():
    assert seats_left_of(6) == [7, 8, 1, 2, 3, 4, 5]
    assert seats_left_of(8)[0] == 1


def test_pick_seat_left_of_highest_win_rate():
    seats = {str(n): _open(str(n)) for n in range(1, 9)}
    seats["2"] = _player("2", stack=40.0, hands_won=3, hands_played=20, name="mid")
    seats["5"] = _player("5", stack=50.0, hands_won=8, hands_played=20, name="best")
    seats["7"] = _player("7", stack=45.0, hands_won=4, hands_played=12, name="ok")
    pick = pick_seat(_snap(seats), buy_in_chips=100.0)
    assert pick is not None
    assert pick.anchor == "6"
    assert pick.target_name == "best"


def test_pick_seat_skips_taken_left_seat():
    seats = {str(n): _open(str(n)) for n in range(1, 9)}
    seats["5"] = _player("5", stack=50.0, hands_won=8, hands_played=20, name="best")
    seats["6"] = _player("6", stack=30.0, hands_won=1, hands_played=4, name="shortsample")
    pick = pick_seat(_snap(seats), buy_in_chips=100.0)
    assert pick is not None
    assert pick.anchor == "7"


def test_pick_seat_ignores_short_stack_and_small_sample():
    seats = {str(n): _open(str(n)) for n in range(1, 9)}
    seats["2"] = _player("2", stack=10.0, hands_won=9, hands_played=10, name="short")
    seats["4"] = _player("4", stack=40.0, hands_won=5, hands_played=9, name="fewhands")
    pick = pick_seat(_snap(seats), buy_in_chips=100.0, rng=random.Random(0))
    assert pick is not None
    assert pick.reason.startswith("random")
    assert pick.target_name is None


def test_qualifying_requires_20bb():
    seats = {
        "1": _player("1", stack=19.9, hands_won=6, hands_played=10, street_bet=1.0),
        "2": _player("2", stack=20.0, hands_won=5, hands_played=10, street_bet=1.0),
    }
    target = qualifying_target(_snap(seats), bb_size=1.0)
    assert target is not None
    assert target.anchor == "2"


def test_snapshot_reads_seat_hud_counts():
    snap = snapshot_from_dom(
        {
            "ok": True,
            "pot": 1.5,
            "board_card_count": 0,
            "hero_to_act": False,
            "action_labels": [],
            "seats": {
                "4": {
                    "anchor": "4",
                    "occupied": True,
                    "stack": 42.0,
                    "name": "reg",
                    "hands_won": 6,
                    "hands_played": 20,
                }
            },
        }
    )
    seat = snap.seats["4"]
    assert seat.hands_won == 6
    assert seat.hands_played == 20
