import json
import tempfile
from pathlib import Path

from src.stats.strategy_pnl import (
    aggregate_strategy_pnl,
    aggregate_strategy_pnl_paths,
    discover_watch_logs,
)


def test_aggregate_hand_pnl_by_strategy():
    lines = [
        {"event": "session_start", "strategy": "pairs_Axs_54s+"},
        {
            "event": "hand_pnl",
            "strategy": "pairs_Axs_54s+",
            "hand_number": 1,
            "profit_chips": 1.0,
            "profit_bb": 2.0,
            "bb_size": 0.5,
        },
        {
            "event": "hand_pnl",
            "strategy": "pairs_Axs_54s+",
            "hand_number": 2,
            "profit_chips": -0.5,
            "profit_bb": -1.0,
            "bb_size": 0.5,
        },
        {
            "event": "hand_pnl",
            "strategy": "simple_preflop",
            "hand_number": 3,
            "profit_chips": 1.5,
            "profit_bb": 3.0,
            "bb_size": 0.5,
        },
    ]
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
        for row in lines:
            f.write(json.dumps(row) + "\n")
        path = Path(f.name)

    report = aggregate_strategy_pnl(path)
    assert report.hand_pnl_rows == 3
    pa = report.strategies["pairs_Axs_54s+"]
    assert pa.hands == 2
    assert pa.profit_bb == 1.0
    assert pa.cumulative_bb == [2.0, 1.0]
    assert pa.bb_per_100 == 50.0
    sp = report.strategies["simple_preflop"]
    assert sp.profit_bb == 3.0


def test_combine_multiple_account_logs():
    def write_log(path: Path, hand_pnl: float) -> None:
        path.write_text(
            json.dumps({"event": "session_start", "strategy": "pairs_Axs_54s+"})
            + "\n"
            + json.dumps(
                {
                    "event": "hand_pnl",
                    "strategy": "pairs_Axs_54s+",
                    "profit_bb": hand_pnl,
                    "profit_chips": hand_pnl * 2,
                }
            )
            + "\n",
            encoding="utf-8",
        )

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        a = root / "dom_watch_brave.jsonl"
        b = root / "dom_watch.jsonl"
        write_log(a, 2.0)
        write_log(b, -1.0)
        report = aggregate_strategy_pnl_paths([a, b])
        row = report.strategies["pairs_Axs_54s+"]
        assert row.hands == 2
        assert row.profit_bb == 1.0
        assert len(report.source_paths) == 2


def test_legacy_pairs_ak_merges_into_canonical_name():
    lines = [
        {"event": "hand_pnl", "strategy": "pairs_ak", "profit_bb": 1.0, "profit_chips": 2.0},
        {"event": "hand_pnl", "strategy": "pairs_Axs_54s+", "profit_bb": 2.0, "profit_chips": 4.0},
    ]
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
        for row in lines:
            f.write(json.dumps(row) + "\n")
        path = Path(f.name)
    report = aggregate_strategy_pnl(path)
    row = report.strategies["pairs_Axs_54s+"]
    assert row.hands == 2
    assert row.profit_bb == 3.0


def test_fake_money_bb2_hands_are_excluded():
    lines = [
        {"event": "session_start", "strategy": "team_bobbymack"},
        {
            "event": "hand_pnl",
            "strategy": "team_bobbymack",
            "profit_chips": 87.0,
            "profit_bb": 43.5,
            "bb_size": 2.0,
        },
        {
            "event": "hand_pnl",
            "strategy": "team_bobbymack",
            "profit_chips": -1.89,
            "profit_bb": -3.78,
            "bb_size": 0.5,
        },
    ]
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
        for row in lines:
            f.write(json.dumps(row) + "\n")
        path = Path(f.name)

    report = aggregate_strategy_pnl(path)
    row = report.strategies["team_bobbymack"]
    assert report.hand_pnl_rows == 1
    assert row.hands == 1
    assert row.profit_bb == -3.78
    assert row.profit_chips == -1.89


def test_discover_watch_logs_includes_team_jsonl(tmp_path):
    (tmp_path / "dom_watch.jsonl").write_text("{}\n", encoding="utf-8")
    (tmp_path / "team_bobbymack.jsonl").write_text("{}\n", encoding="utf-8")
    (tmp_path / "other.jsonl").write_text("{}\n", encoding="utf-8")
    names = [p.name for p in discover_watch_logs(tmp_path)]
    assert names == ["dom_watch.jsonl", "team_bobbymack.jsonl"]