from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.capture.screen import load_image  # noqa: E402
from src.config import load_site_config  # noqa: E402
from src.vision.regions import crop_region  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Save region crops for calibration checks.")
    parser.add_argument("image", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "debug" / "regions")
    parser.add_argument("--config", type=Path, default=ROOT / "config" / "sites" / "rebet.json")
    args = parser.parse_args()

    cfg = load_site_config(args.config)
    frame = load_image(args.image)
    args.out.mkdir(parents=True, exist_ok=True)

    for name in cfg.regions:
        crop = crop_region(frame, cfg.region(name))
        path = args.out / f"{name}.png"
        cv2.imwrite(str(path), crop)
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())