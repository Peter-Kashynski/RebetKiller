import json
import tempfile
from pathlib import Path

from src.stats.strategy_pnl import (
    DAILY_BIG_HAND_MIN_BB,
    aggregate_strategy_pnl_paths,
)


def test_daily_big_hands_over_20bb_wins_only(tmp_path, monkeypatch):
    import src.stats.strategy_pnl as spnl

    monkeypatch.setattr(spnl, "ROOT", tmp_path)
    png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
        b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
        b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
        b"\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    for hn in (2, 3, 4):
        rel = f"runs/hand_shots/test/hand_{hn}.png"
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(png)

    lines = [
        {"event": "session_start", "strategy": "pairs_Axs_54s+", "ts": "2026-12-25T10:00:00+00:00"},
        {
            "event": "hand_pnl",
            "strategy": "pairs_Axs_54s+",
            "ts": "2026-12-25T10:01:00+00:00",
            "profit_chips": 1.0,
            "profit_bb": 2.0,
            "bb_size": 0.5,
            "hand_number": 1,
        },
        {
            "event": "hand_pnl",
            "strategy": "pairs_Axs_54s+",
            "ts": "2026-12-25T10:02:00+00:00",
            "profit_chips": 25.0,
            "profit_bb": 45.0,
            "bb_size": 0.5,
            "hand_number": 2,
            "win_screenshot": "runs/hand_shots/test/hand_2.png",
        },
        {
            "event": "hand_pnl",
            "strategy": "pairs_Axs_54s+",
            "ts": "2026-12-25T10:02:30+00:00",
            "profit_chips": 30.0,
            "profit_bb": 60.0,
            "bb_size": 0.5,
            "hand_number": 3,
            "hand_max_pot": 80.0,
            "win_screenshot": "runs/hand_shots/test/hand_3.png",
        },
        {
            "event": "hand_end",
            "hand_number": 3,
            "action_line": "Hero: Qs Js\n\nYou — raise\n→ pot 80",
        },
        {
            "event": "hand_pnl",
            "strategy": "pairs_Axs_54s+",
            "ts": "2026-12-25T10:03:00+00:00",
            "profit_chips": 28.0,
            "profit_bb": 55.5,
            "bb_size": 0.5,
            "hand_number": 4,
            "win_screenshot": "runs/hand_shots/test/hand_4.png",
        },
    ]
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
        for row in lines:
            f.write(json.dumps(row) + "\n")
        path = Path(f.name)

    report = aggregate_strategy_pnl_paths([path])
    tops = report.daily_top_wins()
    assert "2026-12-25" in tops
    wins = tops["2026-12-25"]
    assert len(wins) == 3
    assert wins[0]["profit_bb"] == 60.0
    assert wins[1]["profit_bb"] == 55.5
    assert wins[2]["profit_bb"] == 45.0
    assert DAILY_BIG_HAND_MIN_BB == 20.0


def test_dashboard_test_capture_lists_on_today(tmp_path, monkeypatch):
    import src.stats.strategy_pnl as spnl

    monkeypatch.setattr(spnl, "ROOT", tmp_path)
    png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
        b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
        b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
        b"\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    shot_rel = "runs/hand_shots/x/a.png"
    (tmp_path / shot_rel).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / shot_rel).write_bytes(png)

    lines = [
        {"event": "session_start", "strategy": "pairs_Axs_54s+", "ts": "2026-12-25T10:00:00+00:00"},
        {
            "event": "hand_pnl",
            "strategy": "pairs_Axs_54s+",
            "ts": "2026-12-25T10:01:00+00:00",
            "profit_chips": -2.0,
            "profit_bb": -4.0,
            "bb_size": 0.5,
            "hand_number": 9,
            "dashboard_screenshot": True,
            "win_screenshot": shot_rel,
        },
    ]
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
        for row in lines:
            f.write(json.dumps(row) + "\n")
        path = Path(f.name)

    report = aggregate_strategy_pnl_paths([path])
    wins = report.daily_top_wins()["2026-12-25"]
    assert len(wins) == 1
    assert wins[0]["is_test_capture"] is True


def test_real_big_win_with_dashboard_flag_is_not_test_capture(tmp_path, monkeypatch):
    import src.stats.strategy_pnl as spnl

    monkeypatch.setattr(spnl, "ROOT", tmp_path)
    png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
        b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
        b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
        b"\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    shot_rel = "runs/hand_shots/x/big.png"
    (tmp_path / shot_rel).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / shot_rel).write_bytes(png)

    lines = [
        {"event": "session_start", "strategy": "pairs_Axs_54s+", "ts": "2026-12-26T21:00:00+00:00"},
        {
            "event": "hand_pnl",
            "strategy": "pairs_Axs_54s+",
            "ts": "2026-12-26T21:06:37+00:00",
            "profit_chips": 23.34,
            "profit_bb": 46.68,
            "bb_size": 0.5,
            "hand_number": 5,
            "hand_max_pot": 46.3,
            "hero_invested_chips": 35.15,
            "dashboard_screenshot": True,
            "win_screenshot": shot_rel,
        },
    ]
    log = tmp_path / "dom_watch.jsonl"
    with log.open("w", encoding="utf-8") as f:
        for row in lines:
            f.write(json.dumps(row) + "\n")

    report = aggregate_strategy_pnl_paths([log])
    wins = report.daily_top_wins()["2026-12-26"]
    assert len(wins) == 1
    assert wins[0]["profit_bb"] == 46.68
    assert wins[0]["is_test_capture"] is True
    assert wins[0]["screenshot_data_url"]


def test_daily_top_wins_embeds_screenshot_data_url(tmp_path, monkeypatch):
    png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
        b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
        b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
        b"\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    shot_rel = "runs/hand_shots/test/hand_1_ts.png"
    shot_path = tmp_path / shot_rel
    shot_path.parent.mkdir(parents=True)
    shot_path.write_bytes(png)

    lines = [
        {"event": "session_start", "strategy": "pairs_Axs_54s+", "ts": "2026-12-25T10:00:00+00:00"},
        {
            "event": "hand_pnl",
            "strategy": "pairs_Axs_54s+",
            "ts": "2026-12-25T10:01:00+00:00",
            "profit_chips": 30.0,
            "profit_bb": 60.0,
            "bb_size": 0.5,
            "hand_number": 1,
            "win_screenshot": shot_rel,
        },
    ]
    log = tmp_path / "dom_watch.jsonl"
    with log.open("w", encoding="utf-8") as f:
        for row in lines:
            f.write(json.dumps(row) + "\n")

    import src.stats.strategy_pnl as spnl

    monkeypatch.setattr(spnl, "ROOT", tmp_path)
    report = aggregate_strategy_pnl_paths([log])

    url = report.daily_top_wins()["2026-12-25"][0]["screenshot_data_url"]
    assert url is not None
    assert url.startswith("data:image/png;base64,")