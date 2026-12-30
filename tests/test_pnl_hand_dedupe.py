import json
from pathlib import Path

from src.stats.strategy_pnl import aggregate_strategy_pnl_paths


def _row(**over):
    rec = {
        "event": "hand_pnl",
        "ts": "2026-12-30T14:00:00+00:00",
        "hand_number": 7,
        "hand_max_pot": 20.0,
        "profit_chips": 10.0,
        "profit_bb": 10.0,
        "bb_size": 1.0,
        "hero_invested_chips": 10.0,
        "source": "chrome",
    }
    rec.update(over)
    return rec


def _write(path: Path, rows) -> Path:
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return path


def test_same_hand_from_two_accounts_is_summed_once(tmp_path):
    a = _write(tmp_path / "dom_watch.jsonl", [_row()])
    b = _write(
        tmp_path / "team_vishy.jsonl",
        [
            _row(
                ts="2026-12-30T14:00:02+00:00",
                profit_chips=-10.0,
                profit_bb=-10.0,
                source="brave",
            )
        ],
    )
    day = aggregate_strategy_pnl_paths([a, b]).sorted_daily()[0]
    assert day.hands == 1
    assert day.profit_chips == 0.0
    assert day.cumulative_bb == [0.0]


def test_same_account_relogging_does_not_double(tmp_path):
    a = _write(
        tmp_path / "dom_watch.jsonl",
        [_row(), _row(ts="2026-12-30T14:00:01+00:00")],
    )
    day = aggregate_strategy_pnl_paths([a]).sorted_daily()[0]
    assert day.hands == 1
    assert day.profit_chips == 10.0


def test_different_hands_stay_separate(tmp_path):
    a = _write(
        tmp_path / "dom_watch.jsonl",
        [
            _row(hand_number=1),
            _row(
                ts="2026-12-30T14:00:30+00:00",
                hand_number=2,
                profit_chips=-10.0,
                profit_bb=-10.0,
            ),
        ],
    )
    day = aggregate_strategy_pnl_paths([a]).sorted_daily()[0]
    assert day.hands == 2


def test_series_is_chronological_across_files(tmp_path):
    a = _write(
        tmp_path / "dom_watch.jsonl",
        [
            _row(ts="2026-12-30T14:05:00+00:00", hand_number=1),
            _row(ts="2026-12-30T14:20:00+00:00", hand_number=2),
        ],
    )
    b = _write(
        tmp_path / "team_vishy.jsonl",
        [_row(ts="2026-12-30T14:10:00+00:00", hand_number=3, source="brave")],
    )
    day = aggregate_strategy_pnl_paths([a, b]).sorted_daily()[0]
    assert day.times == sorted(day.times)