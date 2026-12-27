"""Embed P&L aggregates into strategy-profitability.canvas.tsx."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

from datetime import datetime, timezone

from src.config import ROOT
from src.stats.strategy_pnl import aggregate_strategy_pnl_paths, discover_watch_logs

DATA_START = "// GENERATED_PNL_DATA_START"
DATA_END = "// GENERATED_PNL_DATA_END"
LIVE_START = "// GENERATED_PNL_LIVE_START"
LIVE_END = "// GENERATED_PNL_LIVE_END"

DASHBOARD_JSON_NAME = "strategy_pnl_dashboard.json"
PNL_RELOAD_REQUEST_NAME = "pnl_canvas_reload_request.json"
PNL_RELOAD_HTTP_HOST = "127.0.0.1"
PNL_RELOAD_HTTP_PORT = 18765
PNL_REFRESH_POLL_S = 0.5
_last_pnl_reload_poll_at: float = 0.0


def canvas_sidecar_path(canvas_path: Path) -> Path:
    return canvas_path.with_name(
        canvas_path.name.replace(".canvas.tsx", ".canvas.data.json")
    )


def _dashboard_payload(report) -> dict:
    payload = report.to_dict()
    payload["dashboard_updated_at"] = datetime.now(timezone.utc).isoformat()
    return payload


def _live_dashboard_payload(report) -> dict:
    """LIVE snapshot without screenshot blobs so the canvas can compile."""
    payload = _dashboard_payload(report)
    wins = payload.get("daily_top_wins")
    if not isinstance(wins, dict):
        return payload
    slim: dict = {}
    for day, rows in wins.items():
        slim_rows = []
        for row in rows:
            item = dict(row)
            item["screenshot_data_url"] = None
            slim_rows.append(item)
        slim[day] = slim_rows
    payload["daily_top_wins"] = slim
    return payload


def dashboard_json_path(*, runs_dir: Path | None = None) -> Path:
    root_runs = runs_dir or (ROOT / "runs")
    return root_runs / DASHBOARD_JSON_NAME


def pnl_reload_request_path(*, runs_dir: Path | None = None) -> Path:
    root_runs = runs_dir or (ROOT / "runs")
    return root_runs / PNL_RELOAD_REQUEST_NAME


def write_canvas_sidecar(
    report,
    *,
    canvas_path: Path | None = None,
) -> Path:
    """Bump the canvas sidecar reload tick. Keep the sidecar small.

    Dashboard aggregates (and screenshot data URLs) live in the canvas embed /
    live snapshot. A multi-megabyte sidecar made Reload clicks fail to persist.
    """
    del report  # Tick-only; aggregates are written to the canvas TSX.
    target = canvas_path or default_profit_canvas_path()
    sidecar = canvas_sidecar_path(target)
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    existing: dict = {}
    if sidecar.is_file():
        try:
            existing = json.loads(sidecar.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            existing = {}
    existing.pop("pnlDashboard", None)
    handled = existing.get("pnlRefreshHandledNonce")
    if isinstance(handled, (int, float)) and handled > 1_000_000_000_000:
        existing["pnlRefreshHandledNonce"] = int(existing.get("pnlRefreshNonce") or 0)
    existing["pnlReloadTick"] = int(datetime.now(timezone.utc).timestamp() * 1000)
    sidecar.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    return sidecar


def slim_canvas_sidecar(*, canvas_path: Path | None = None) -> bool:
    """Drop a bloated dashboard payload so canvas Reload clicks can persist."""
    target = canvas_path or default_profit_canvas_path()
    sidecar = canvas_sidecar_path(target)
    if not sidecar.is_file():
        return False
    try:
        size = sidecar.stat().st_size
    except OSError:
        return False
    try:
        data = json.loads(sidecar.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    if not isinstance(data, dict):
        return False
    handled = data.get("pnlRefreshHandledNonce")
    insane_handled = isinstance(handled, (int, float)) and handled > 1_000_000_000_000
    if "pnlDashboard" not in data and size < 50_000 and not insane_handled:
        return False
    data.pop("pnlDashboard", None)
    if insane_handled:
        data["pnlRefreshHandledNonce"] = _sane_refresh_nonce(data.get("pnlRefreshNonce"))
    _write_sidecar_json(sidecar, data)
    return True


def update_canvas_live_snapshot(
    canvas_path: Path, report, *, quiet: bool = True
) -> bool:
    """Patch STRATEGY_PNL_LIVE only (smaller than full embed; for manual reload)."""
    if not canvas_path.is_file():
        if not quiet:
            print(f"Canvas not found: {canvas_path}", file=__import__("sys").stderr)
        return False
    payload = json.dumps(_live_dashboard_payload(report), indent=2)
    text = canvas_path.read_text(encoding="utf-8")
    pattern = re.compile(
        re.escape(LIVE_START) + r".*?" + re.escape(LIVE_END),
        re.DOTALL,
    )
    if not pattern.search(text):
        if not quiet:
            print(
                f"Canvas missing {LIVE_START} … {LIVE_END} markers; skip live refresh.",
                file=__import__("sys").stderr,
            )
        return False

    def _inject(_match: re.Match[str]) -> str:
        return (
            f"{LIVE_START}\nexport const STRATEGY_PNL_LIVE: PnlDashboardData = {payload};\n"
            f"{LIVE_END}"
        )

    canvas_path.write_text(pattern.sub(_inject, text), encoding="utf-8")
    return True


def write_dashboard_json(
    report,
    *,
    runs_dir: Path | None = None,
    canvas_path: Path | None = None,
    write_sidecar: bool = False,
    update_live_snapshot: bool = False,
    quiet: bool = True,
) -> Path:
    """Lightweight snapshot for canvas reload (does not rewrite main embed)."""
    path = dashboard_json_path(runs_dir=runs_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = _dashboard_payload(report)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    if write_sidecar:
        write_canvas_sidecar(report, canvas_path=canvas_path)
    if update_live_snapshot:
        target = canvas_path or default_profit_canvas_path()
        update_canvas_live_snapshot(target, report, quiet=quiet)
    return path


def default_profit_canvas_path() -> Path:
    slug = "c-Users-glitter8831-OneDrive-Desktop-Projects-RebetKiller"
    return (
        Path.home()
        / ".cursor"
        / "projects"
        / slug
        / "canvases"
        / "strategy-profitability.canvas.tsx"
    )


def update_canvas_embed(
    canvas_path: Path, report, *, quiet: bool = True
) -> bool:
    if not canvas_path.is_file():
        if not quiet:
            print(f"Canvas not found: {canvas_path}", file=__import__("sys").stderr)
        return False
    payload = json.dumps(report.to_dict(), indent=2)
    text = canvas_path.read_text(encoding="utf-8")
    pattern = re.compile(
        re.escape(DATA_START) + r".*?" + re.escape(DATA_END),
        re.DOTALL,
    )
    if not pattern.search(text):
        if not quiet:
            print(
                f"Canvas missing {DATA_START} … {DATA_END} markers; skip refresh.",
                file=__import__("sys").stderr,
            )
        return False

    def _inject(_match: re.Match[str]) -> str:
        return (
            f"{DATA_START}\nexport const STRATEGY_PNL_DATA: PnlDashboardData = {payload};\n"
            f"{DATA_END}"
        )

    canvas_path.write_text(pattern.sub(_inject, text), encoding="utf-8")
    return True


# Avoid shadowing if a param is ever named like the function above.
_patch_embedded_pnl_canvas = update_canvas_embed


def refresh_profit_dashboard_from_runs(
    *,
    runs_dir: Path | None = None,
    canvas_path: Path | None = None,
    chip_usd_per_chip: float = 1.0,
    quiet: bool = True,
    patch_canvas_embed: bool = False,
    update_live_snapshot: bool = False,
    write_sidecar: bool = False,
) -> bool:
    """Re-read dom_watch*.jsonl; always write runs/strategy_pnl_dashboard.json."""
    root_runs = runs_dir or (ROOT / "runs")
    paths = discover_watch_logs(root_runs)
    if not paths:
        return False
    report = aggregate_strategy_pnl_paths(
        paths, chip_usd_per_chip=chip_usd_per_chip
    )
    target = canvas_path or default_profit_canvas_path()
    write_dashboard_json(
        report,
        runs_dir=root_runs,
        canvas_path=target,
        write_sidecar=write_sidecar,
        update_live_snapshot=update_live_snapshot,
        quiet=quiet,
    )
    if not patch_canvas_embed:
        return True
    return _patch_embedded_pnl_canvas(target, report, quiet=quiet)


def refresh_strategy_profitability_canvas(
    report,
    *,
    canvas_path: Path | None = None,
    quiet: bool = True,
) -> bool:
    """Same work as `strategy_profitability.py --update-canvas` for a report."""
    target = canvas_path or default_profit_canvas_path()
    write_dashboard_json(
        report,
        canvas_path=target,
        write_sidecar=True,
        update_live_snapshot=True,
        quiet=quiet,
    )
    ok_embed = update_canvas_embed(target, report, quiet=quiet)
    return ok_embed


def _read_sidecar_json(sidecar: Path) -> dict:
    if not sidecar.is_file():
        return {}
    try:
        return json.loads(sidecar.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _write_sidecar_json(sidecar: Path, data: dict) -> None:
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    sidecar.write_text(json.dumps(data, indent=2), encoding="utf-8")


def set_canvas_pnl_reload_handled(*, canvas_path: Path | None = None, nonce: int) -> None:
    target = canvas_path or default_profit_canvas_path()
    sidecar = canvas_sidecar_path(target)
    data = _read_sidecar_json(sidecar)
    data["pnlRefreshHandledNonce"] = int(nonce)
    _write_sidecar_json(sidecar, data)


def write_pnl_reload_request(*, runs_dir: Path | None = None) -> int:
    """Bump on-disk reload request (canvas HTTP or CLI). Returns new nonce."""
    path = pnl_reload_request_path(runs_dir=runs_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    data: dict = {}
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}
    nonce = int(data.get("nonce") or 0) + 1
    data["nonce"] = nonce
    data["requested_at"] = datetime.now(timezone.utc).isoformat()
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return nonce


def _sane_refresh_nonce(value: object) -> int:
    """Ignore a millisecond timestamp stored in the nonce slot by older handlers."""
    try:
        nonce = int(value or 0)
    except (TypeError, ValueError):
        return 0
    if nonce > 1_000_000_000_000:
        return 0
    return nonce


def _sidecar_reload_request_pending(data: dict) -> int | None:
    requested_at = int(data.get("pnlReloadRequestedAt") or 0)
    handled_at = int(data.get("pnlReloadRequestHandledAt") or 0)
    if requested_at > handled_at:
        return requested_at
    return None


def _file_reload_request_pending(*, runs_dir: Path | None = None) -> int | None:
    path = pnl_reload_request_path(runs_dir=runs_dir)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    nonce = int(data.get("nonce") or 0)
    handled = int(data.get("handled_nonce") or 0)
    if nonce > handled:
        return nonce
    return None


def _mark_reload_handled(
    *,
    canvas_path: Path,
    sidecar_data: dict,
    refresh_nonce: int | None,
    request_handled_at: int | None = None,
    file_nonce: int | None,
    runs_dir: Path | None = None,
) -> None:
    sidecar = canvas_sidecar_path(canvas_path)
    sidecar_data.pop("pnlDashboard", None)
    if refresh_nonce is not None:
        sidecar_data["pnlRefreshHandledNonce"] = refresh_nonce
    elif _sane_refresh_nonce(sidecar_data.get("pnlRefreshHandledNonce")) == 0:
        sidecar_data["pnlRefreshHandledNonce"] = _sane_refresh_nonce(
            sidecar_data.get("pnlRefreshNonce")
        )
    if request_handled_at is not None:
        sidecar_data["pnlReloadRequestHandledAt"] = request_handled_at
    if file_nonce is not None:
        req_path = pnl_reload_request_path(runs_dir=runs_dir)
        try:
            file_data = json.loads(req_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            file_data = {}
        file_data["handled_nonce"] = file_nonce
        req_path.write_text(json.dumps(file_data, indent=2), encoding="utf-8")
    _write_sidecar_json(sidecar, sidecar_data)


def _run_profit_dashboard_reload(
    *,
    canvas_path: Path,
    runs_dir: Path | None = None,
    quiet: bool,
) -> bool:
    if not refresh_profit_dashboard_from_runs(
        canvas_path=canvas_path,
        runs_dir=runs_dir,
        quiet=quiet,
        patch_canvas_embed=True,
        update_live_snapshot=True,
        write_sidecar=True,
    ):
        return False
    return True


def _consume_pending_reload_request(
    *,
    canvas_path: Path,
    runs_dir: Path | None = None,
    quiet: bool,
) -> bool:
    sidecar = canvas_sidecar_path(canvas_path)
    data = _read_sidecar_json(sidecar)
    refresh_nonce = _sane_refresh_nonce(data.get("pnlRefreshNonce"))
    handled_nonce = _sane_refresh_nonce(data.get("pnlRefreshHandledNonce"))
    sidecar_req = _sidecar_reload_request_pending(data)
    file_req = _file_reload_request_pending(runs_dir=runs_dir)
    if refresh_nonce <= handled_nonce and sidecar_req is None and file_req is None:
        return False
    if not _run_profit_dashboard_reload(
        canvas_path=canvas_path, runs_dir=runs_dir, quiet=quiet
    ):
        return False
    data = _read_sidecar_json(sidecar)
    mark_refresh = refresh_nonce if refresh_nonce > handled_nonce else None
    _mark_reload_handled(
        canvas_path=canvas_path,
        sidecar_data=data,
        refresh_nonce=mark_refresh,
        request_handled_at=sidecar_req,
        file_nonce=file_req,
        runs_dir=runs_dir,
    )
    if not quiet:
        print("★ Profit canvas: reloaded from logs")
    return True


def poll_canvas_pnl_reload_request(*, quiet: bool = True) -> bool:
    """Handle canvas Reload (sidecar nonce, reload stamp, or runs request file)."""
    global _last_pnl_reload_poll_at
    now = time.monotonic()
    if now - _last_pnl_reload_poll_at < PNL_REFRESH_POLL_S:
        return False
    _last_pnl_reload_poll_at = now
    target = default_profit_canvas_path()
    return _consume_pending_reload_request(
        canvas_path=target, runs_dir=ROOT / "runs", quiet=quiet
    )


def _start_pnl_reload_http_server() -> None:
    from http.server import BaseHTTPRequestHandler, HTTPServer
    import threading

    target = default_profit_canvas_path()
    runs_dir = ROOT / "runs"

    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:  # noqa: A003
            return

        def _handle_reload(self) -> None:
            write_pnl_reload_request(runs_dir=runs_dir)
            ok = _consume_pending_reload_request(
                canvas_path=target, runs_dir=runs_dir, quiet=False
            )
            if ok:
                self.send_response(204)
            else:
                self.send_response(500)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()

        def do_GET(self) -> None:
            if self.path.rstrip("/") != "/reload":
                self.send_error(404)
                return
            self._handle_reload()

        def do_POST(self) -> None:
            if self.path.rstrip("/") != "/reload":
                self.send_error(404)
                return
            self._handle_reload()

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()

    def _run() -> None:
        try:
            server = HTTPServer(
                (PNL_RELOAD_HTTP_HOST, PNL_RELOAD_HTTP_PORT), _Handler
            )
        except OSError:
            # Another bot or the reload watcher already owns the port.
            return
        print(
            f"Reload HTTP listening on "
            f"http://{PNL_RELOAD_HTTP_HOST}:{PNL_RELOAD_HTTP_PORT}/reload",
            file=__import__("sys").stderr,
        )
        server.serve_forever()

    thread = threading.Thread(target=_run, name="pnl-reload-http", daemon=True)
    thread.start()


_reload_bg_started = False


def ensure_pnl_reload_background(*, poll_s: float = 0.35) -> None:
    """Keep handling canvas Reload clicks for the life of this process."""
    global _reload_bg_started
    if _reload_bg_started:
        return
    _reload_bg_started = True
    _start_pnl_reload_http_server()

    def _loop() -> None:
        target = default_profit_canvas_path()
        runs_dir = ROOT / "runs"
        while True:
            try:
                slim_canvas_sidecar(canvas_path=target)
                _consume_pending_reload_request(
                    canvas_path=target, runs_dir=runs_dir, quiet=True
                )
            except Exception:
                pass
            time.sleep(poll_s)

    import threading

    thread = threading.Thread(
        target=_loop, name="pnl-reload-watch", daemon=True
    )
    thread.start()


def poll_canvas_pnl_reload_loop(*, poll_s: float = 0.35) -> None:
    """Standalone watcher when the poker bot is not running."""
    ensure_pnl_reload_background(poll_s=poll_s)
    while True:
        time.sleep(3600)


def refresh_profit_canvas_from_runs(
    *,
    runs_dir: Path | None = None,
    canvas_path: Path | None = None,
    chip_usd_per_chip: float = 1.0,
    quiet: bool = True,
) -> bool:
    """Patch embedded canvas data (use sparingly — remounts open canvas tabs)."""
    return refresh_profit_dashboard_from_runs(
        runs_dir=runs_dir,
        canvas_path=canvas_path,
        chip_usd_per_chip=chip_usd_per_chip,
        quiet=quiet,
        patch_canvas_embed=True,
    )