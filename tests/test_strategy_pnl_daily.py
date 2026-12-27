import json
import tempfile
from pathlib import Path

from src.stats.strategy_pnl import LEGACY_HAND_PNL_DAY, aggregate_strategy_pnl


def test_daily_buckets_by_report_timezone():
    lines = [
        {
            "event": "session_start",
            "strategy": "pairs_Axs_54s+",
            "ts": "2025-12-24T10:00:00+00:00",
        },
        {
            "event": "hand_pnl",
            "strategy": "pairs_Axs_54s+",
            "ts": "2025-12-24T10:05:00+00:00",
            "profit_chips": 2.0,
            "profit_bb": 4.0,
            "bb_size": 0.5,
            "hero_saw_flop": True,
        },
        {
            "event": "hand_pnl",
            "strategy": "pairs_Axs_54s+",
            "ts": "2025-12-25T08:00:00+00:00",
            "profit_chips": -0.5,
            "profit_bb": -1.0,
            "bb_size": 0.5,
        },
        {
            "event": "hand_pnl",
            "strategy": "pairs_Axs_54s+",
            "profit_chips": 1.0,
            "profit_bb": 2.0,
            "bb_size": 0.5,
        },
    ]
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
        for row in lines:
            f.write(json.dumps(row) + "\n")
        path = Path(f.name)

    report = aggregate_strategy_pnl(path, chip_usd_per_chip=1.0)
    d = {x.date: x for x in report.sorted_daily()}
    assert d["2025-12-24"].hands == 1
    assert d["2025-12-24"].profit_bb == 4.0
    assert d["2025-12-24"].flop_hands == 1
    dec25 = next(d for d in report.sorted_daily() if d.date.endswith("12-25"))
    assert dec25.date == "2026-12-25"
    assert dec25.hands == 2
    assert dec25.profit_bb == 1.0
    payload = report.to_dict()
    assert payload["daily"][0]["date"] == "2025-12-24"
    assert payload["daily"][0]["profit_usd"] == 2.0


def test_utc_after_midnight_buckets_previous_us_evening():
    """2026-12-26T00:05Z is still Dec 25 evening in America/New_York."""
    lines = [
        {
            "event": "session_start",
            "strategy": "pairs_Axs_54s+",
            "ts": "2026-12-25T20:00:00+00:00",
        },
        {
            "event": "hand_pnl",
            "strategy": "pairs_Axs_54s+",
            "ts": "2026-12-26T00:05:00+00:00",
            "profit_chips": 1.0,
            "profit_bb": 2.0,
            "bb_size": 0.5,
        },
    ]
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
        for row in lines:
            f.write(json.dumps(row) + "\n")
        path = Path(f.name)

    daily = aggregate_strategy_pnl(path).sorted_daily()
    assert len(daily) == 1
    assert daily[0].date.endswith("12-25")
    assert daily[0].hands == 1


def test_same_month_day_different_year_merges_for_display():
    """2025-12-25 and 2026-12-25 must be one daily bucket (chart labels use MM-DD)."""
    lines = [
        {
            "event": "session_start",
            "strategy": "pairs_Axs_54s+",
            "ts": "2025-12-25T10:00:00+00:00",
        },
        {
            "event": "hand_pnl",
            "strategy": "pairs_Axs_54s+",
            "ts": "2025-12-25T10:01:00+00:00",
            "profit_chips": 1.0,
            "profit_bb": 2.0,
            "bb_size": 0.5,
        },
        {
            "event": "hand_pnl",
            "strategy": "pairs_Axs_54s+",
            "ts": "2026-12-25T18:01:00+00:00",
            "profit_chips": 0.0,
            "profit_bb": 0.0,
            "bb_size": 0.5,
        },
    ]
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
        for row in lines:
            f.write(json.dumps(row) + "\n")
        path = Path(f.name)

    daily = aggregate_strategy_pnl(path).sorted_daily()
    assert len(daily) == 1
    assert daily[0].date == "2026-12-25"
    assert daily[0].hands == 2
    assert daily[0].profit_bb == 2.0
    assert daily[0].cumulative_bb == [2.0, 2.0]


def test_daily_cumulative_bb_resets_each_day():
    lines = [
        {
            "event": "session_start",
            "strategy": "pairs_Axs_54s+",
            "ts": "2026-12-26T15:00:00+00:00",
        },
        {
            "event": "hand_pnl",
            "strategy": "pairs_Axs_54s+",
            "ts": "2026-12-26T15:01:00+00:00",
            "profit_chips": 1.0,
            "profit_bb": 2.0,
            "bb_size": 0.5,
        },
        {
            "event": "hand_pnl",
            "strategy": "pairs_Axs_54s+",
            "ts": "2026-12-26T16:01:00+00:00",
            "profit_chips": -0.5,
            "profit_bb": -1.0,
            "bb_size": 0.5,
        },
        {
            "event": "hand_pnl",
            "strategy": "pairs_Axs_54s+",
            "ts": "2026-12-27T15:01:00+00:00",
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
    daily = {row.date: row for row in report.sorted_daily()}
    assert daily["2026-12-26"].cumulative_bb == [2.0, 1.0]
    assert daily["2026-12-27"].cumulative_bb == [3.0]
    payload = {row["date"]: row for row in report.to_dict()["daily"]}
    assert payload["2026-12-26"]["cumulative_bb"] == [2.0, 1.0]
    assert payload["2026-12-27"]["cumulative_bb"] == [3.0]


def test_day_restart_drops_earlier_today_hands_and_screenshots(tmp_path, monkeypatch):
    import src.stats.strategy_pnl as spnl

    monkeypatch.setattr(spnl, "ROOT", tmp_path)
    png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
        b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
        b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
        b"\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    shot = tmp_path / "runs/hand_shots/test/old.png"
    shot.parent.mkdir(parents=True, exist_ok=True)
    shot.write_bytes(png)
    log = tmp_path / "team_bobbymack.jsonl"
    lines = [
        {"event": "session_start", "strategy": "team_bobbymack"},
        {
            "event": "hand_pnl",
            "strategy": "team_bobbymack",
            "ts": "2026-12-26T20:00:00+00:00",
            "profit_chips": 1.0,
            "profit_bb": 2.0,
            "bb_size": 0.5,
        },
        {
            "event": "hand_pnl",
            "strategy": "team_bobbymack",
            "ts": "2026-12-27T20:00:00+00:00",
            "profit_chips": 12.0,
            "profit_bb": 24.0,
            "bb_size": 0.5,
            "win_screenshot": "runs/hand_shots/test/old.png",
        },
        {
            "event": "hand_pnl",
            "strategy": "team_bobbymack",
            "ts": "2026-12-27T22:45:00+00:00",
            "profit_chips": -0.5,
            "profit_bb": -1.0,
            "bb_size": 0.5,
        },
    ]
    log.write_text("".join(json.dumps(row) + "\n" for row in lines), encoding="utf-8")
    spnl.write_day_restart(
        runs_dir=tmp_path,
        started_at=spnl.datetime.fromisoformat("2026-12-27T22:40:00+00:00"),
    )

    report = spnl.aggregate_strategy_pnl(log)
    daily = {row.date: row for row in report.sorted_daily()}
    assert daily["2026-12-26"].hands == 1
    assert daily["2026-12-26"].profit_bb == 2.0
    assert daily["2026-12-27"].hands == 1
    assert daily["2026-12-27"].profit_bb == -1.0
    assert report.daily_top_wins() == {}
    assert report.strategies["team_bobbymack"].hands == 2