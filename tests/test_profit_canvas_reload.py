import json
from pathlib import Path
from unittest.mock import patch

import src.stats.profit_canvas as profit_canvas
from src.stats.profit_canvas import (
    canvas_sidecar_path,
    poll_canvas_pnl_reload_request,
    set_canvas_pnl_reload_handled,
)


def test_poll_canvas_reload_when_nonce_bumps(tmp_path: Path):
    canvas = tmp_path / "strategy-profitability.canvas.tsx"
    canvas.write_text(
        "// GENERATED_PNL_DATA_START\nexport const STRATEGY_PNL_DATA = {} as const;\n"
        "// GENERATED_PNL_DATA_END\n"
        "// GENERATED_PNL_LIVE_START\nexport const STRATEGY_PNL_LIVE = {} as const;\n"
        "// GENERATED_PNL_LIVE_END\n",
        encoding="utf-8",
    )
    sidecar = canvas_sidecar_path(canvas)
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    sidecar.write_text(
        json.dumps({"pnlRefreshNonce": 2, "pnlRefreshHandledNonce": 1}),
        encoding="utf-8",
    )
    with patch(
        "src.stats.profit_canvas.default_profit_canvas_path",
        return_value=canvas,
    ), patch(
        "src.stats.profit_canvas.refresh_profit_dashboard_from_runs",
        return_value=True,
    ) as refresh:
        assert poll_canvas_pnl_reload_request(quiet=True)
        refresh.assert_called_once()
    handled = json.loads(sidecar.read_text(encoding="utf-8"))
    assert handled.get("pnlRefreshHandledNonce") == 2


def test_reload_keeps_refresh_nonce_separate_from_timestamp(tmp_path: Path):
    canvas = tmp_path / "strategy-profitability.canvas.tsx"
    canvas.write_text(
        "// GENERATED_PNL_DATA_START\nexport const STRATEGY_PNL_DATA = {} as const;\n"
        "// GENERATED_PNL_DATA_END\n"
        "// GENERATED_PNL_LIVE_START\nexport const STRATEGY_PNL_LIVE = {} as const;\n"
        "// GENERATED_PNL_LIVE_END\n",
        encoding="utf-8",
    )
    sidecar = canvas_sidecar_path(canvas)
    sidecar.write_text(
        json.dumps(
            {
                "pnlRefreshNonce": 4,
                "pnlRefreshHandledNonce": 3,
                "pnlReloadRequestedAt": 1_798_319_536_225,
                "pnlReloadRequestHandledAt": 1_798_318_331_911,
            }
        ),
        encoding="utf-8",
    )
    profit_canvas._last_pnl_reload_poll_at = 0.0
    with patch(
        "src.stats.profit_canvas.default_profit_canvas_path",
        return_value=canvas,
    ), patch(
        "src.stats.profit_canvas.refresh_profit_dashboard_from_runs",
        return_value=True,
    ):
        assert poll_canvas_pnl_reload_request(quiet=True)
    handled = json.loads(sidecar.read_text(encoding="utf-8"))
    assert handled.get("pnlRefreshHandledNonce") == 4
    assert handled.get("pnlReloadRequestHandledAt") == 1_798_319_536_225


def test_poll_canvas_reload_ignored_when_already_handled(tmp_path: Path):
    canvas = tmp_path / "x.canvas.tsx"
    sidecar = canvas_sidecar_path(canvas)
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    sidecar.write_text(
        json.dumps({"pnlRefreshNonce": 3, "pnlRefreshHandledNonce": 3}),
        encoding="utf-8",
    )
    with patch(
        "src.stats.profit_canvas.default_profit_canvas_path",
        return_value=canvas,
    ), patch(
        "src.stats.profit_canvas.refresh_profit_dashboard_from_runs",
    ) as refresh:
        assert not poll_canvas_pnl_reload_request(quiet=True)
        refresh.assert_not_called()


def test_set_canvas_pnl_reload_handled(tmp_path: Path):
    canvas = tmp_path / "y.canvas.tsx"
    sidecar = canvas_sidecar_path(canvas)
    set_canvas_pnl_reload_handled(canvas_path=canvas, nonce=9)
    data = json.loads(sidecar.read_text(encoding="utf-8"))
    assert data["pnlRefreshHandledNonce"] == 9


def test_timestamp_in_handled_nonce_does_not_block_reload(tmp_path: Path):
    canvas = tmp_path / "strategy-profitability.canvas.tsx"
    canvas.write_text(
        "// GENERATED_PNL_DATA_START\nexport const STRATEGY_PNL_DATA = {} as const;\n"
        "// GENERATED_PNL_DATA_END\n"
        "// GENERATED_PNL_LIVE_START\nexport const STRATEGY_PNL_LIVE = {} as const;\n"
        "// GENERATED_PNL_LIVE_END\n",
        encoding="utf-8",
    )
    sidecar = canvas_sidecar_path(canvas)
    sidecar.write_text(
        json.dumps(
            {
                "pnlRefreshNonce": 12,
                "pnlRefreshHandledNonce": 1_798_319_789_850,
            }
        ),
        encoding="utf-8",
    )
    profit_canvas._last_pnl_reload_poll_at = 0.0
    with patch(
        "src.stats.profit_canvas.default_profit_canvas_path",
        return_value=canvas,
    ), patch(
        "src.stats.profit_canvas.refresh_profit_dashboard_from_runs",
        return_value=True,
    ) as refresh:
        assert poll_canvas_pnl_reload_request(quiet=True)
        refresh.assert_called_once()
    handled = json.loads(sidecar.read_text(encoding="utf-8"))
    assert handled.get("pnlRefreshHandledNonce") == 12


def test_write_canvas_sidecar_drops_dashboard_payload(tmp_path: Path):
    from src.stats.profit_canvas import write_canvas_sidecar

    canvas = tmp_path / "strategy-profitability.canvas.tsx"
    canvas.write_text("canvas", encoding="utf-8")
    sidecar = canvas_sidecar_path(canvas)
    sidecar.write_text(
        json.dumps(
            {
                "pnlRefreshNonce": 3,
                "pnlDashboard": {"hand_pnl_rows": 9, "strategies": {}},
            }
        ),
        encoding="utf-8",
    )
    write_canvas_sidecar(object(), canvas_path=canvas)
    data = json.loads(sidecar.read_text(encoding="utf-8"))
    assert "pnlDashboard" not in data
    assert data["pnlRefreshNonce"] == 3
    assert isinstance(data.get("pnlReloadTick"), int)


def test_slim_canvas_sidecar_removes_bloated_dashboard(tmp_path: Path):
    from src.stats.profit_canvas import slim_canvas_sidecar

    canvas = tmp_path / "strategy-profitability.canvas.tsx"
    sidecar = canvas_sidecar_path(canvas)
    sidecar.write_text(
        json.dumps(
            {
                "pnlRefreshNonce": 4,
                "pnlRefreshHandledNonce": 1_798_319_840_044,
                "pnlDashboard": {"blob": "x" * 1000},
            }
        ),
        encoding="utf-8",
    )
    assert slim_canvas_sidecar(canvas_path=canvas)
    data = json.loads(sidecar.read_text(encoding="utf-8"))
    assert "pnlDashboard" not in data
    assert data["pnlRefreshHandledNonce"] == 4