"""Poll CDP and run top-up only (no poker strategy)."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.actuation.dom_clicker import (  # noqa: E402
    leave_seat_visible,
    take_seat_visible,
)
from src.actuation.top_up import (  # noqa: E402
    TopUpConfig,
    TopUpRunner,
    _hero_seated,
    _hero_stack,
    top_up_config_from_dom,
)
from src.dom.rebet_reader import DomConfig, RebetDomReader  # noqa: E402
from src.dom.snapshot_from_dom import snapshot_from_dom  # noqa: E402


def _status_line(reader: RebetDomReader, runner: TopUpRunner, snap) -> str:
    in_seq = runner.phase != "idle"
    stack = _hero_stack(
        snap, runner.prefer_anchor, anchor_fallback=in_seq
    )
    stack_s = f"{stack:.2f}" if stack is not None else "—"
    seated = _hero_seated(snap, runner.prefer_anchor, anchor_fallback=in_seq)
    return (
        f"phase={runner.phase} stack={stack_s} seated={seated} "
        f"leave={leave_seat_visible(reader)} take_dialog={take_seat_visible(reader)} "
        f"folded={snap.hero_folded} to_act={snap.hero_to_act}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Test leave → re-buy top-up via CDP only (no src.main / strategy)."
    )
    parser.add_argument(
        "--dom-config",
        type=Path,
        default=ROOT / "config" / "dom" / "rebet.json",
    )
    parser.add_argument("--cdp-url", help="Override cdp_url from dom config.")
    parser.add_argument(
        "--fps",
        type=float,
        default=3.0,
        help="Poll rate while running (default 3).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Skip fold/to-act gates; still requires stack below threshold to leave.",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Actually click (default is dry-run / would-click only).",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Exit after one successful top-up or sequence timeout.",
    )
    parser.add_argument(
        "--status-interval",
        type=float,
        default=2.0,
        help="Seconds between status lines while waiting (default 2).",
    )
    args = parser.parse_args()

    dom_cfg = DomConfig.load(args.dom_config)
    if args.cdp_url:
        dom_cfg.cdp_url = args.cdp_url

    cfg = top_up_config_from_dom(dom_cfg)
    if args.force:
        cfg = TopUpConfig(
            enabled=cfg.enabled,
            buy_in_chips=cfg.buy_in_chips,
            threshold=cfg.threshold,
            test_mode=True,
        )

    dry_run = not args.execute
    interval = 1.0 / max(args.fps, 0.25)
    reader = RebetDomReader(dom_config=dom_cfg)
    runner = TopUpRunner(cfg)

    mode = "DRY-RUN" if dry_run else "EXECUTE"
    print(f"Top-up test [{mode}] CDP {dom_cfg.cdp_url}")
    print(f"  buy-in config={cfg.buy_in_chips:.0f} threshold={cfg.threshold:.0%}")
    if args.force:
        print("  --force: skip fold/to-act checks (stack threshold still applies)")
    else:
        print("  Normal gates: folded, not your turn, stack below threshold, LEAVE visible")
    if dry_run:
        print("  Add --execute to send real clicks.")
    print("Ctrl+C to stop.\n")

    last_status = 0.0
    try:
        while True:
            dom = reader.read()
            if dom is None:
                print(f"DOM read failed: {reader.last_error}")
                time.sleep(interval)
                continue
            snap = snapshot_from_dom(dom)
            now = time.monotonic()
            if now - last_status >= args.status_interval:
                print(_status_line(reader, runner, snap))
                last_status = now

            active_before = runner.phase != "idle"
            runner.tick(reader, snap, dry_run=dry_run)
            if args.once and active_before and runner.phase == "idle":
                print("Done (returned to idle).")
                return 0

            time.sleep(interval)
    except KeyboardInterrupt:
        print("\nStopped.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())