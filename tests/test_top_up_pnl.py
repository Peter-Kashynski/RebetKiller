from src.state.tracker import HandTracker


def test_note_top_up_zeroes_rebuy_profit():
    tracker = HandTracker()
    tracker._hand_open = True
    tracker.hand_pnl_stack_open = 34.81
    tracker.hand_pnl_stack_last = 34.81
    tracker.note_top_up(34.81, 50.0)
    profit = tracker.hero_hand_profit_chips(50.0, bb_size=0.5)
    assert profit is not None
    assert abs(profit) < 0.05


def test_top_up_jsonl_ignored_by_pnl_aggregate(tmp_path):
    import json
    from src.stats.strategy_pnl import aggregate_strategy_pnl_paths

    log = tmp_path / "x.jsonl"
    log.write_text(
        json.dumps(
            {
                "event": "top_up",
                "ts": "2026-12-25T12:00:00Z",
                "stack_before": 34.81,
                "stack_after": 50.0,
            }
        )
        + "\n"
        + json.dumps(
            {
                "event": "hand_pnl",
                "strategy": "pairs_ak",
                "ts": "2026-12-25T12:01:00Z",
                "profit_chips": 5.0,
                "profit_bb": 10.0,
                "bb_size": 0.5,
                "hero_saw_flop": True,
                "buy_in_excluded_chips": 15.19,
                "hero_stack_start": 34.81,
                "hero_stack_end": 39.81,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    report = aggregate_strategy_pnl_paths([log], default_strategy="pairs_ak")
    assert report.hand_pnl_rows == 1
    day = report.sorted_daily()[0]
    assert day.wins == 1
    assert abs(day.profit_bb - 10.0) < 0.01