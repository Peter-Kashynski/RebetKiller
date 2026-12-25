from __future__ import annotations

import cv2
import numpy as np

from src.config import SiteConfig


def count_board_cards(board_bgr: np.ndarray, cfg: SiteConfig) -> int:
    """Estimate how many community cards are visible in the board ROI."""
    if board_bgr.size == 0:
        return 0

    edge_count = _count_card_boxes(board_bgr, cfg, mode="edges")
    bright_count = _count_card_boxes(board_bgr, cfg, mode="bright")
    return min(max(edge_count, bright_count), 5)


def _count_card_boxes(board_bgr: np.ndarray, cfg: SiteConfig, *, mode: str) -> int:
    h, w = board_bgr.shape[:2]
    frame_area = float(h * w)
    min_ratio = float(cfg.vision.get("board_card_min_area_ratio", 0.0005))
    max_ratio = float(cfg.vision.get("board_card_max_area_ratio", 0.02))

    if mode == "edges":
        gray = cv2.cvtColor(board_bgr, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray, (5, 5), 0)
        work = cv2.Canny(blur, 30, 100)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        work = cv2.morphologyEx(work, cv2.MORPH_CLOSE, kernel, iterations=2)
    else:
        lab = cv2.cvtColor(board_bgr, cv2.COLOR_BGR2LAB)
        l_chan = lab[:, :, 0]
        _, work = cv2.threshold(l_chan, 165, 255, cv2.THRESH_BINARY)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        work = cv2.morphologyEx(work, cv2.MORPH_CLOSE, kernel, iterations=2)

    contours, _ = cv2.findContours(work, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes: list[tuple[int, int, int, int]] = []
    for c in contours:
        area = cv2.contourArea(c)
        if area < min_ratio * frame_area or area > max_ratio * frame_area:
            continue
        x, y, bw, bh = cv2.boundingRect(c)
        aspect = bw / float(bh) if bh else 0
        min_h = 0.28 if mode == "bright" else 0.32
        if 0.4 <= aspect <= 1.2 and bh >= h * min_h:
            boxes.append((x, y, bw, bh))

    return len(_merge_overlapping_boxes(boxes))


def street_from_board_count(count: int) -> str:
    if count <= 0:
        return "preflop"
    if count == 3:
        return "flop"
    if count == 4:
        return "turn"
    if count >= 5:
        return "river"
    # 1–2 visible cards: animation / partial deal — treat as current street in progress
    if count < 3:
        return "preflop"
    return "unknown"


def _merge_overlapping_boxes(
    boxes: list[tuple[int, int, int, int]],
) -> list[tuple[int, int, int, int]]:
    if not boxes:
        return []
    boxes = sorted(boxes, key=lambda b: b[0])
    merged: list[tuple[int, int, int, int]] = []
    for box in boxes:
        if not merged:
            merged.append(box)
            continue
        x, y, w, h = box
        mx, my, mw, mh = merged[-1]
        overlap = max(0, min(mx + mw, x + w) - max(mx, x))
        if overlap > min(w, mw) * 0.3:
            nx0 = min(mx, x)
            ny0 = min(my, y)
            nx1 = max(mx + mw, x + w)
            ny1 = max(my + mh, y + h)
            merged[-1] = (nx0, ny0, nx1 - nx0, ny1 - ny0)
        else:
            merged.append(box)
    return merged