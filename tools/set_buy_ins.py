import json
from pathlib import Path

BUY_INS = {"rebet_brave_private.json": 80.0, "rebet_vivaldi.json": 50.0, "rebet_edge.json": 50.0}
THRESHOLD = 0.9
d = Path("config/dom")

for p in sorted(d.glob("*.json")):
    cfg = json.loads(p.read_text(encoding="utf-8"))
    before = cfg.get("top_up_buy_in_chips")
    if p.name in BUY_INS:
        cfg["top_up_buy_in_chips"] = BUY_INS[p.name]
        if cfg.get("top_up_rebuy_chips", 0) > BUY_INS[p.name]:
            cfg["top_up_rebuy_chips"] = BUY_INS[p.name]
    cfg["top_up_threshold"] = THRESHOLD
    p.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    print(f"{p.name}: buy-in {before} -> {cfg.get('top_up_buy_in_chips')} · threshold 0.9 · reseats under {cfg['top_up_buy_in_chips'] * THRESHOLD:g}")
