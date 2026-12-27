import json
from pathlib import Path


def sub(path, old, new):
    p = Path(path)
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    old, new = old.replace("\n", nl), new.replace("\n", nl)
    if s.count(old) != 1:
        raise SystemExit(f"{path}: anchor {s.count(old)}x: {old[:60]!r}")
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("ok", path)


M = "src/decision/team_preflop.py"

sub(M, "    blocked_odds_multiplier: float = 2.0", "    blocked_pair_odds: float = 25.0")

sub(
    M,
    '            blocked_odds_multiplier=float(data.get("blocked_odds_multiplier", 2.0)),',
    '            blocked_pair_odds=float(data.get("blocked_pair_odds", 25.0)),',
)

sub(
    M,
    "    need = to_call * team.pair_implied_odds * team.blocked_odds_multiplier",
    "    need = to_call * team.blocked_pair_odds",
)

cp = Path("config/team/team.json")
cfg = json.loads(cp.read_text(encoding="utf-8-sig"))
cfg.pop("blocked_odds_multiplier", None)
cfg["blocked_pair_odds"] = 25.0
cp.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
print("ok config/team/team.json")