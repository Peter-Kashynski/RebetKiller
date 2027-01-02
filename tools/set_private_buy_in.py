import json
from pathlib import Path

p = Path("config/dom/rebet_brave_private.json")
d = json.loads(p.read_text(encoding="utf-8"))
before = d.get("top_up_buy_in_chips")
d["top_up_buy_in_chips"] = 80
if d.get("top_up_rebuy_chips", 0) > 80:
    d["top_up_rebuy_chips"] = 80
p.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
print(f"top_up_buy_in_chips {before} -> 80")
print(json.dumps(d, indent=2))
