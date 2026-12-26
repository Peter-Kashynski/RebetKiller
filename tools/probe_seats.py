"""One-shot: print seat chip labels on the ReBet CDP tab."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.actuation.dom_clicker import (
    _CLICK_EMPTY_SEAT_JS,
    click_empty_seat,
    take_seat_visible,
)
from src.dom.rebet_reader import DomConfig, RebetDomReader

PROBE_JS = r"""
(() => {
  const seats = [];
  for (const seat of document.querySelectorAll("[data-request-seat-anchor]")) {
    const anchor = seat.getAttribute("data-request-seat-anchor");
    const ps = [...seat.querySelectorAll("p")].map((p) => (p.textContent || "").trim()).slice(0, 5);
    const light = seat.querySelector('p[data-tcm-color*="global.light"]');
    seats.push({
      anchor,
      labels: ps,
      light: light ? (light.textContent || "").trim() : null,
      lightColor: light ? light.getAttribute("data-tcm-color") : null,
    });
  }
  const buttons = [...document.querySelectorAll("button")]
    .map((b) => (b.textContent || "").replace(/\s+/g, " ").trim())
    .filter((t) => /take|join|sit|seat/i.test(t))
    .slice(0, 8);
  return {
    url: location.href.slice(0, 100),
    seatCount: seats.length,
    seats,
    buttons,
  };
})()
"""


def main() -> int:
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--cdp-url", default="http://127.0.0.1:9224")
    p.add_argument("--dom-config", type=Path, default=ROOT / "config" / "dom" / "rebet_brave_private.json")
    p.add_argument("--click", action="store_true", help="Try click_empty_seat (live click)")
    args = p.parse_args()

    base = DomConfig.load(args.dom_config)
    cfg = DomConfig(
        cdp_url=args.cdp_url,
        page_url_contains=base.page_url_contains,
        top_up_enabled=base.top_up_enabled,
        top_up_buy_in_chips=base.top_up_buy_in_chips,
        top_up_rebuy_chips=base.top_up_rebuy_chips,
        top_up_threshold=base.top_up_threshold,
    )
    reader = RebetDomReader(dom_config=cfg)
    try:
        session = reader._ensure_session()  # noqa: SLF001
        info = session.evaluate(PROBE_JS)
        print("probe:", info)
        print("take_seat_visible:", take_seat_visible(reader))
        if args.click:
            raw = session.evaluate(f"({_CLICK_EMPTY_SEAT_JS})(null)")
            print("click_raw:", raw, type(raw).__name__)
            res = click_empty_seat(reader, dry_run=False)
            print("click_empty_seat:", res.ok, res.reason, res.label)
            print("take_after:", take_seat_visible(reader))
    except Exception as exc:
        print("error:", exc, reader.last_error)
        return 1
    finally:
        reader.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())