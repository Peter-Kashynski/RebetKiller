from __future__ import annotations

"""
Simple calibration helper: prints mouse position as normalized coords.

Usage:
  1. Open the poker table full-screen on the target monitor.
  2. Run: python tools/calibrate.py
  3. Hover the mouse over pot center, board center, Fold button, etc.
  4. Press Enter to log normalized (x, y) — uses primary monitor dimensions.
  5. Paste values into config/sites/rebet.json region boxes [x, y, w, h].
"""

import argparse
import sys

import mss
import pyautogui


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--monitor", type=int, default=1, help="mss monitor index (default 1)")
    args = parser.parse_args()

    with mss.mss() as sct:
        mon = sct.monitors[min(max(args.monitor, 1), len(sct.monitors) - 1)]
        left, top = mon["left"], mon["top"]
        width, height = mon["width"], mon["height"]

    print(f"Monitor {args.monitor}: {width}x{height} at ({left}, {top})")
    print("Hover target, then press Enter (Ctrl+C to quit).")

    try:
        while True:
            input()
            x, y = pyautogui.position()
            nx = (x - left) / width
            ny = (y - top) / height
            print(f"  pixel=({x}, {y})  normalized=({nx:.4f}, {ny:.4f})")
    except KeyboardInterrupt:
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())