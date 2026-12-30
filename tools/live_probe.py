"""Watch the hero stack read and list CDP targets."""

from __future__ import annotations

import sys
import time

from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.dom.cdp import list_targets
from src.dom.rebet_reader import DomConfig, RebetDomReader

url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:9224"
for target in list_targets(url):
    print(f"TARGET {target.id} | {target.title!r} | {target.url}")

reader = RebetDomReader(dom_config=DomConfig(cdp_url=url))
for i in range(6):
    dom = reader.read() or {}
    seats = dom.get("seats") or {}
    hero = next((a for a, s in seats.items() if s.get("is_hero")), None)
    stack = (seats.get(hero) or {}).get("stack") if hero else None
    occupied = dom.get("occupied_seat_count")
    print(f"{i} hero_anchor={hero} hero_stack={stack} occupied={occupied} url={reader.page_url()}")
    time.sleep(1.0)
reader.close()
