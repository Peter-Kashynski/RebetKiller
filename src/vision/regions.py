from __future__ import annotations

import numpy as np

from src.config import Region


def crop_region(frame: np.ndarray, region: Region) -> np.ndarray:
    h, w = frame.shape[:2]
    x0 = int(region.x * w)
    y0 = int(region.y * h)
    x1 = int((region.x + region.w) * w)
    y1 = int((region.y + region.h) * h)
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(w, x1), min(h, y1)
    if x1 <= x0 or y1 <= y0:
        return frame[0:0, 0:0].copy()
    return frame[y0:y1, x0:x1].copy()


def region_center_pixels(frame: np.ndarray, region: Region) -> tuple[int, int]:
    w, h = frame.shape[1], frame.shape[0]
    cx = int((region.x + region.w / 2) * w)
    cy = int((region.y + region.h / 2) * h)
    return cx, cy