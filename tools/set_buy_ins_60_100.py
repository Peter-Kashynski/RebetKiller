import json
from pathlib import Path

BUY = {
    "rebet_brave.json": 60.0,
    "rebet_brave_private.json": 60.0,
    "rebet_edge.json": 100.0,
    "rebet_vivaldi.json": 100.0,
}
d = Path("config/dom")
for p in sorted(d.glob("*.json")):
    cfg = json.loads(p.read_text(encoding="utf-8"))
    before = cfg.get("top_up_buy_in_chips")
    if p.name in BUY:
        cfg["top_up_buy_in_chips"] = BUY[p.name]
        if cfg.get("top_up_rebuy_chips", 0) > BUY[p.name]:
            cfg["top_up_rebuy_chips"] = BUY[p.name]
    cfg["min_players_at_table"] = 0
    p.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    print(f"{p.name}: buy-in {before} -> {cfg.get('top_up_buy_in_chips')} · min_players 0")
