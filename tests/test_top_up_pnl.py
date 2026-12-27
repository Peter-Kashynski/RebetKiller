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


def test_note_top_up_after_leave_dip_zeroes_profit():
    """Open stack still 25 in tracker after cashier dip to 13.98 → reseat 25."""
    tracker = HandTracker()
    tracker._hand_open = True
    tracker.hand_pnl_stack_open = 25.0
    tracker.hand_pnl_stack_last = 25.0
    tracker.note_top_up(13.98, 25.0)
    profit = tracker.hero_hand_profit_chips(25.0, bb_size=0.5)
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


def test_aggregate_zeros_fake_reseat_loss(tmp_path):
    import json
    from src.stats.strategy_pnl import aggregate_strategy_pnl_paths

    log = tmp_path / "x.jsonl"
    log.write_text(
        json.dumps(
            {
                "event": "hand_pnl",
                "strategy": "pairs_ak",
                "ts": "2026-12-26T20:00:00Z",
                "profit_chips": -11.02,
                "profit_bb": -22.04,
                "bb_size": 0.5,
                "hero_saw_flop": False,
                "buy_in_excluded_chips": 11.02,
                "hero_stack_start": 25.0,
                "hero_stack_end": 25.0,
                "hand_max_pot": 1.0,
                "hero_invested_chips": 0.0,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    report = aggregate_strategy_pnl_paths([log], default_strategy="pairs_ak")
    row = report.strategies["pairs_Axs_54s+"]
    assert abs(row.profit_bb) < 0.01