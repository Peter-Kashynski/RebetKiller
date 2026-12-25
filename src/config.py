from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SITE_CONFIG = ROOT / "config" / "sites" / "rebet.json"


@dataclass(frozen=True)
class Region:
    x: float
    y: float
    w: float
    h: float

    def as_tuple(self) -> tuple[float, float, float, float]:
        return (self.x, self.y, self.w, self.h)


@dataclass
class SiteConfig:
    name: str
    regions: dict[str, Region]
    window_title_contains: str | None
    monitor_index: int
    capture_crop: Region | None
    table_slot: int | None
    vision: dict[str, float | int]

    def region(self, key: str) -> Region:
        if key not in self.regions:
            raise KeyError(f"Unknown region '{key}' in site config")
        return self.regions[key]


def load_site_config(path: Path | None = None) -> SiteConfig:
    path = path or DEFAULT_SITE_CONFIG
    raw = json.loads(path.read_text(encoding="utf-8"))
    regions = {
        name: Region(x=r[0], y=r[1], w=r[2], h=r[3])
        for name, r in raw["regions"].items()
    }
    capture = raw.get("capture", {})
    crop_raw = capture.get("region")
    capture_crop = None
    if crop_raw:
        capture_crop = Region(x=crop_raw[0], y=crop_raw[1], w=crop_raw[2], h=crop_raw[3])
    slot = capture.get("table_slot")
    return SiteConfig(
        name=raw["name"],
        regions=regions,
        window_title_contains=capture.get("window_title_contains"),
        monitor_index=int(capture.get("monitor_index", 1)),
        capture_crop=capture_crop,
        table_slot=int(slot) if slot is not None else None,
        vision=dict(raw.get("vision", {})),
    )