from src.actuation.table_caps import TableCapStore, table_key_from_url
from src.actuation.top_up import TopUpConfig, TopUpRunner, needs_top_up
from src.state.hand_state import HandSnapshot
from src.state.seat_state import SeatSnapshot

TABLE = "https://play.rebet.app/poker-v2/4781f4ca-125b-4f5d-af38-ebe177e9a583"
OTHER = "https://play.rebet.app/poker-v2/99999999-aaaa-4f5d-af38-ebe177e9a583"


class _Reader:
    def __init__(self, url):
        self.url = url

    def page_url(self):
        return self.url


def _snap(stack):
    return HandSnapshot(
        street="preflop",
        board_card_count=0,
        pot=0.0,
        hero_to_act=False,
        action_labels=[],
        check_call_mode=None,
        seats={
            "3": SeatSnapshot(anchor="3", occupied=True, stack=stack, is_hero=True),
        },
    )


def test_table_key_from_url():
    assert table_key_from_url(TABLE) == "4781f4ca-125b-4f5d-af38-ebe177e9a583"
    assert table_key_from_url("https://play.rebet.app/lobby") is None
    assert table_key_from_url(None) is None


def test_stored_cap_beats_config_after_restart(tmp_path):
    store = TableCapStore(tmp_path / "caps.json")
    store.set(table_key_from_url(TABLE), 25.0)

    runner = TopUpRunner(cfg=TopUpConfig(buy_in_chips=50.0, threshold=0.8))
    runner._cap_store = store
    runner._apply_stored_table_cap(_Reader(TABLE))

    assert runner.table_buy_in() == 25.0
    assert not needs_top_up(_snap(24.0), runner.cfg, buy_in_chips=25.0)


def test_switching_table_drops_stored_cap(tmp_path):
    store = TableCapStore(tmp_path / "caps.json")
    store.set(table_key_from_url(TABLE), 25.0)

    runner = TopUpRunner(cfg=TopUpConfig(buy_in_chips=50.0, threshold=0.8))
    runner._cap_store = store
    runner._apply_stored_table_cap(_Reader(TABLE))
    assert runner.table_buy_in() == 25.0

    runner._apply_stored_table_cap(_Reader(OTHER))
    assert runner.table_buy_in() == 50.0


def test_guess_does_not_write_the_store(tmp_path):
    store = TableCapStore(tmp_path / "caps.json")
    runner = TopUpRunner(cfg=TopUpConfig(buy_in_chips=50.0, threshold=0.8))
    runner._cap_store = store
    runner._apply_stored_table_cap(_Reader(TABLE))

    runner.remember_table_buy_in(25.0)
    assert store.get(table_key_from_url(TABLE)) is None

    runner._persist_cap()
    assert store.get(table_key_from_url(TABLE)) == 25.0
