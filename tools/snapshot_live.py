from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.capture.screen import capture_monitor  # noqa: E402
from src.config import load_site_config  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Save one live frame from a monitor (for calibration)."
    )
    parser.add_argument("--monitor", type=int, help="Override config monitor_index")
    parser.add_argument(
        "--config",
        type=Path,
        default=ROOT / "config" / "sites" / "rebet_chrome_fullscreen.json",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "tests" / "fixtures" / "live_snap.png",
    )
    parser.add_argument("--slot", type=int, choices=[0, 1, 2], help="Vertical table slot")
    args = parser.parse_args()

    cfg = load_site_config(args.config)
    mon = args.monitor if args.monitor is not None else cfg.monitor_index
    slot = args.slot if args.slot is not None else cfg.table_slot
    frame = capture_monitor(mon, crop=cfg.capture_crop, table_slot=slot)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(args.out), frame)
    print(json.dumps({"saved": str(args.out), "size": [frame.shape[1], frame.shape[0]]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())