from __future__ import annotations

import random
import time

import numpy as np
import pyautogui

from src.config import SiteConfig
from src.decision.action import Action, ActionKind
from src.vision.regions import region_center_pixels

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.05


def execute_action(
    frame: np.ndarray,
    cfg: SiteConfig,
    action: Action,
    *,
    dry_run: bool = True,
) -> tuple[int, int] | None:
    if action.kind == ActionKind.NONE:
        return None

    if action.kind == ActionKind.CHECK:
        region = cfg.region("button_check_call")
    elif action.kind == ActionKind.CALL:
        region = cfg.region("button_check_call")
    else:
        return None

    x, y = region_center_pixels(frame, region)
    if dry_run:
        return x, y

    time.sleep(random.uniform(0.15, 0.45))
    pyautogui.click(x, y)
    return x, y