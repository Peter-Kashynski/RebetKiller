from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.dom.rebet_reader import DomConfig, RebetDomReader  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="One-shot ReBet DOM snapshot via Chrome CDP.")
    parser.add_argument(
        "--dom-config",
        type=Path,
        default=ROOT / "config" / "dom" / "rebet.json",
    )
    parser.add_argument("--cdp-url", help="Override cdp_url from dom config.")
    args = parser.parse_args()

    cfg = DomConfig.load(args.dom_config)
    if args.cdp_url:
        cfg.cdp_url = args.cdp_url

    from src.dom.cdp import list_targets

    targets = list_targets(cfg.cdp_url)
    reader = RebetDomReader(dom_config=cfg)
    snap = reader.read()
    if snap is None:
        out: dict = {"ok": False, "error": reader.last_error}
        if targets:
            out["cdp_pages"] = [{"title": t.title, "url": t.url} for t in targets]
        print(json.dumps(out, indent=2))
        return 1
    print(json.dumps(snap, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())