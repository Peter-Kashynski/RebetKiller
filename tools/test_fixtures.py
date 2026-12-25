from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.analyze import analyze_frame  # noqa: E402
from src.capture.screen import load_image, prepare_frame  # noqa: E402
from src.config import load_site_config  # noqa: E402
from src.state.tracker import HandTracker  # noqa: E402
from src.vision.ocr import read_call_amount, tesseract_available  # noqa: E402
from src.vision.regions import crop_region  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Print game state for each fixture PNG.")
    parser.add_argument(
        "--config",
        type=Path,
        default=ROOT / "config" / "sites" / "rebet_chrome_tab.json",
    )
    parser.add_argument("--fixtures", type=Path, default=ROOT / "tests" / "fixtures")
    args = parser.parse_args()

    cfg = load_site_config(args.config)
    print(f"Tesseract: {tesseract_available()}\n")

    for path in sorted(args.fixtures.glob("*.png")):
        if path.name == "sample_table.png":
            continue
        frame = prepare_frame(load_image(path), cfg, from_monitor=False)
        raw = analyze_frame(frame, cfg)
        tracker = HandTracker()
        snap, _ = tracker.update(raw)
        snap, _ = tracker.update(raw)
        action_roi = crop_region(frame, cfg.region("action_bar"))
        to_call = read_call_amount(action_roi)

        row = {
            "file": path.name,
            "street": snap.street,
            "board_cards": snap.board_card_count,
            "pot": snap.pot,
            "hero_to_act": snap.hero_to_act,
            "labels": snap.action_labels,
            "to_call": to_call,
        }
        print(json.dumps(row))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())