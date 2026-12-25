from __future__ import annotations

import base64
import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

try:
    import websocket
except ImportError:  # pragma: no cover
    websocket = None  # type: ignore


@dataclass
class CdpTarget:
    id: str
    title: str
    url: str
    web_socket_debugger_url: str


def list_targets(cdp_base_url: str) -> list[CdpTarget]:
    url = cdp_base_url.rstrip("/") + "/json/list"
    with urllib.request.urlopen(url, timeout=3.0) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    out: list[CdpTarget] = []
    for item in raw:
        if item.get("type") != "page":
            continue
        ws = item.get("webSocketDebuggerUrl")
        if not ws:
            continue
        out.append(
            CdpTarget(
                id=str(item.get("id", "")),
                title=str(item.get("title", "")),
                url=str(item.get("url", "")),
                web_socket_debugger_url=str(ws),
            )
        )
    return out


def pick_target(targets: list[CdpTarget], *, url_contains: str | None) -> CdpTarget | None:
    if not targets:
        return None
    if url_contains:
        needle = url_contains.lower()
        for t in targets:
            if needle in t.url.lower():
                return t
        return None
    return targets[0]


def evaluate_expression(ws_url: str, expression: str, *, timeout: float = 5.0) -> Any:
    session = CdpSession(ws_url, timeout=timeout)
    try:
        return session.evaluate(expression)
    finally:
        session.close()


class CdpSession:
    """Reuse one CDP WebSocket for many Runtime.evaluate calls."""

    def __init__(self, ws_url: str, *, timeout: float = 5.0) -> None:
        self.ws_url = ws_url
        self.timeout = timeout
        self._conn: Any = None
        self._msg_id = 0

    def connect(self) -> None:
        if websocket is None:
            raise RuntimeError("websocket-client is not installed (pip install websocket-client)")
        if self._conn is not None:
            return
        self._conn = websocket.create_connection(self.ws_url, timeout=self.timeout)
        self._conn.settimeout(self.timeout)

    def evaluate(self, expression: str) -> Any:
        result = self.call(
            "Runtime.evaluate",
            {
                "expression": expression,
                "returnByValue": True,
                "awaitPromise": True,
            },
        )
        inner = result.get("result", {})
        if inner.get("type") == "undefined":
            return None
        return inner.get("value")

    def call(self, method: str, params: dict[str, Any] | None = None) -> Any:
        self.connect()
        assert self._conn is not None
        self._msg_id += 1
        msg_id = self._msg_id
        frame: dict[str, Any] = {"id": msg_id, "method": method}
        if params is not None:
            frame["params"] = params
        self._conn.send(json.dumps(frame))
        while True:
            payload = json.loads(self._conn.recv())
            if payload.get("id") != msg_id:
                continue
            if "error" in payload:
                raise RuntimeError(payload["error"].get("message", str(payload["error"])))
            return payload.get("result", {})

    def capture_screenshot_png(self) -> bytes:
        """Full viewport PNG via Page.captureScreenshot."""
        self.call("Page.enable", {})
        result = self.call(
            "Page.captureScreenshot",
            {"format": "png", "fromSurface": True, "captureBeyondViewport": False},
        )
        data = result.get("data")
        if not data:
            raise RuntimeError("CDP captureScreenshot returned no data")
        return base64.b64decode(data)

    def close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:  # noqa: BLE001
                pass
            self._conn = None


def cdp_available() -> bool:
    return websocket is not None