from __future__ import annotations

from pathlib import Path
import mss
import numpy as np
from PIL import Image

from src.config import Region, SiteConfig


def capture_monitor(
    monitor_index: int = 1,
    *,
    crop: Region | None = None,
    table_slot: int | None = None,
) -> np.ndarray:
    """
    BGR image of a monitor, optionally cropped.

    table_slot: 0=top, 1=middle, 2=bottom third (vertical multi-table layout).
    crop: normalized [0-1] rectangle applied after table_slot split.
    """
    with mss.mss() as sct:
        monitors = sct.monitors
        idx = min(max(monitor_index, 1), len(monitors) - 1)
        mon = monitors[idx]
        region = {
            "left": mon["left"],
            "top": mon["top"],
            "width": mon["width"],
            "height": mon["height"],
        }

        if table_slot is not None:
            slot = max(0, min(int(table_slot), 2))
            third = region["height"] // 3
            region["top"] = region["top"] + slot * third
            region["height"] = third

        if crop is not None:
            region["left"] += int(crop.x * region["width"])
            region["top"] += int(crop.y * region["height"])
            region["width"] = int(crop.w * region["width"])
            region["height"] = int(crop.h * region["height"])

        shot = sct.grab(region)
        rgb = np.asarray(shot)[:, :, :3]
        return rgb[:, :, ::-1].copy()


def load_image(path: Path | str) -> np.ndarray:
    path = Path(path)
    pil = Image.open(path).convert("RGB")
    rgb = np.asarray(pil)
    return rgb[:, :, ::-1].copy()


def capture_for_config(cfg: SiteConfig) -> np.ndarray:
    return capture_monitor(
        cfg.monitor_index,
        crop=cfg.capture_crop,
        table_slot=cfg.table_slot,
    )


def prepare_frame(frame: np.ndarray, cfg: SiteConfig, *, from_monitor: bool) -> np.ndarray:
    if from_monitor:
        return frame
    if cfg.capture_crop is not None:
        from src.vision.regions import crop_region

        return crop_region(frame, cfg.capture_crop)
    return frame


def image_size(frame: np.ndarray) -> tuple[int, int]:
    h, w = frame.shape[:2]
    return w, h