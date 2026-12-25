from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.capture.screen import capture_for_config, load_image, prepare_frame  # noqa: E402
from src.config import load_site_config  # noqa: E402


_COLORS = {
    "pot": (0, 255, 255),
    "board": (0, 255, 0),
    "hero_avatar": (0, 165, 255),
    "hero_cards": (255, 255, 0),
    "action_bar": (255, 0, 255),
    "button_fold": (0, 0, 255),
    "button_check_call": (255, 0, 0),
    "button_bet_raise": (0, 200, 0),
    "bet_presets": (0, 255, 128),
}


def _draw_regions(frame, cfg) -> None:
    h, w = frame.shape[:2]
    for name, region in cfg.regions.items():
        x0 = int(region.x * w)
        y0 = int(region.y * h)
        x1 = int((region.x + region.w) * w)
        y1 = int((region.y + region.h) * h)
        color = _COLORS.get(name, (200, 200, 200))
        cv2.rectangle(frame, (x0, y0), (x1, y1), color, 2)
        cv2.putText(
            frame,
            name,
            (x0 + 4, max(y0 + 18, 16)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            color,
            1,
            cv2.LINE_AA,
        )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Draw region boxes on a capture — see what the bot reads."
    )
    parser.add_argument("--image", type=Path, help="Fixture PNG; omit for live monitor grab")
    parser.add_argument(
        "--config",
        type=Path,
        default=ROOT / "config" / "sites" / "rebet_chrome_vertical.json",
    )
    parser.add_argument("--monitor", type=int, help="Override monitor_index for live grab")
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "debug" / "regions_overlay.png",
    )
    args = parser.parse_args()

    cfg = load_site_config(args.config)
    if args.monitor is not None:
        cfg.monitor_index = args.monitor

    if args.image:
        frame = prepare_frame(load_image(args.image), cfg, from_monitor=False)
        source = f"image {args.image} (+ config capture crop)"
    else:
        frame = capture_for_config(cfg)
        source = (
            f"monitor {cfg.monitor_index}"
            f" slot={cfg.table_slot} crop={cfg.capture_crop}"
        )

    annotated = frame.copy()
    _draw_regions(annotated, cfg)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(args.out), annotated)
    h, w = frame.shape[:2]
    print(f"Source: {source}")
    print(f"Capture size: {w} x {h} pixels")
    print(f"Saved overlay: {args.out}")
    print("Open the PNG — each labeled box is what OCR/vision uses for that field.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())