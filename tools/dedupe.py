from pathlib import Path

p = Path("src/decision/team_preflop.py")
targets = {
    "    fold_to_open_bb: float = 3.0",
    '            fold_to_open_bb=float(data.get("fold_to_open_bb", 3.0)),',
    "    pair_implied_odds: float = 12.0",
    '            pair_implied_odds=float(data.get("pair_implied_odds", 12.0)),',
    "    blocked_pair_odds: float = 25.0",
    '            blocked_pair_odds=float(data.get("blocked_pair_odds", 25.0)),',
    "    blocked_draw_multiplier: float = 1.0",
    '            blocked_draw_multiplier=float(data.get("blocked_draw_multiplier", 1.0)),',
}
seen = set()
out = []
removed = 0
for line in p.read_text(encoding="utf-8").splitlines(keepends=True):
    key = line.rstrip("\r\n")
    if key in targets:
        if key in seen:
            removed += 1
            continue
        seen.add(key)
    out.append(line)
p.write_text("".join(out), encoding="utf-8")
print("removed", removed)