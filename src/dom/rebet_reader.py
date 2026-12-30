from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.config import ROOT
from src.dom.cdp import CdpSession, CdpTarget, cdp_available, list_targets, pick_target

_SNAPSHOT_JS_PATH = Path(__file__).with_name("rebet_snapshot.js")
_OBSERVER_JS_PATH = Path(__file__).with_name("rebet_observer.js")
_REVISION_JS = "(() => (window.__rkDom && window.__rkDom.revision) ?? null)()"


@dataclass
class DomConfig:
    cdp_url: str = "http://127.0.0.1:9222"
    page_url_contains: str | None = "rebet"
    top_up_enabled: bool = True
    top_up_buy_in_chips: float = 100.0
    top_up_rebuy_chips: float = 80.0
    top_up_threshold: float = 0.9
    top_up_auto_reseat_when_unseated: bool = False
    min_players_at_table: int = 0

    @classmethod
    def load(cls, path: Path | None) -> DomConfig:
        if path is None:
            path = ROOT / "config" / "dom" / "rebet.json"
        if not path.is_file():
            return cls()
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            cdp_url=str(data.get("cdp_url", cls.cdp_url)),
            page_url_contains=data.get("page_url_contains", cls.page_url_contains),
            top_up_enabled=bool(data.get("top_up_enabled", True)),
            top_up_buy_in_chips=float(data.get("top_up_buy_in_chips", 100.0)),
            top_up_rebuy_chips=float(data.get("top_up_rebuy_chips", 80.0)),
            top_up_threshold=float(data.get("top_up_threshold", 0.9)),
            top_up_auto_reseat_when_unseated=bool(
                data.get("top_up_auto_reseat_when_unseated", False)
            ),
            min_players_at_table=int(data.get("min_players_at_table", 0)),
        )


class RebetDomReader:
    """Poll ReBet table state from Chrome DevTools Protocol (page DOM)."""

    def __init__(self, *, dom_config: DomConfig | None = None) -> None:
        self.cfg = dom_config or DomConfig.load(None)
        self._target: CdpTarget | None = None
        self._session: CdpSession | None = None
        self._snapshot_js = _SNAPSHOT_JS_PATH.read_text(encoding="utf-8")
        self._observer_js = _OBSERVER_JS_PATH.read_text(encoding="utf-8")
        self._observer_installed = False
        self.last_error: str | None = None
        self.last_dom_revision: int | None = None

    def close(self) -> None:
        if self._session is not None:
            self._session.close()
            self._session = None
        self._observer_installed = False

    def ensure_dom_observer(self) -> bool:
        """Install MutationObserver in the table page (idempotent)."""
        if not cdp_available():
            self.last_error = "websocket-client not installed"
            return False
        try:
            session = self._ensure_session()
            session.evaluate(self._observer_js)
            self._observer_installed = True
            self.last_error = None
            return True
        except Exception as exc:  # noqa: BLE001
            self.last_error = str(exc)
            self._reset_session()
            return False

    def dom_revision(self) -> int | None:
        """Cheap counter bumped when poker DOM mutates (needs ensure_dom_observer)."""
        if not cdp_available():
            return None
        try:
            session = self._ensure_session()
            if not self._observer_installed:
                self.ensure_dom_observer()
            raw = session.evaluate(_REVISION_JS)
            if raw is None:
                return None
            rev = int(raw)
            self.last_dom_revision = rev
            self.last_error = None
            return rev
        except Exception as exc:  # noqa: BLE001
            self.last_error = str(exc)
            self._reset_session()
            return None

    def page_url(self) -> str | None:
        """Live URL of the attached table tab (used as table identity)."""
        if not cdp_available():
            return None
        try:
            session = self._ensure_session()
            url = session.evaluate("location.href")
            return str(url) if url else None
        except Exception:  # noqa: BLE001
            return None

    def read(self) -> dict[str, Any] | None:
        if not cdp_available():
            self.last_error = "websocket-client not installed"
            return None
        try:
            session = self._ensure_session()
            value = session.evaluate(self._snapshot_js)
            if not isinstance(value, dict):
                self.last_error = "CDP returned non-object"
                return None
            self.last_error = None
            return value
        except Exception as exc:  # noqa: BLE001 — surface once per poll
            self.last_error = str(exc)
            self._reset_session()
            return None

    def capture_page_png(self) -> bytes | None:
        """Full-page PNG of the poker table tab."""
        if not cdp_available():
            self.last_error = "websocket-client not installed"
            return None
        try:
            session = self._ensure_session()
            data = session.capture_screenshot_png()
            self.last_error = None
            return data
        except Exception as exc:  # noqa: BLE001
            self.last_error = str(exc)
            self._reset_session()
            return None

    def _ensure_session(self) -> CdpSession:
        target = self._ensure_target()
        if self._session is None:
            self._session = CdpSession(target.web_socket_debugger_url)
        return self._session

    def _reset_session(self) -> None:
        if self._session is not None:
            self._session.close()
            self._session = None
        self._target = None
        self._observer_installed = False

    def _ensure_target(self) -> CdpTarget:
        if self._target is not None:
            return self._target
        targets = list_targets(self.cfg.cdp_url)
        target = pick_target(targets, url_contains=self.cfg.page_url_contains)
        if target is None:
            hint = self.cfg.page_url_contains or ""
            raise RuntimeError(
                f"No CDP page target at {self.cfg.cdp_url}"
                + (f" with URL containing {hint!r}" if hint else "")
                + " — open the table in the debug Chrome window."
            )
        self._target = target
        return target