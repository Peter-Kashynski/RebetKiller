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


sub(
    "src/decision/team_preflop.py",
    '        return Action(ActionKind.FOLD, f"{role_reason}_fold_to_raise")',
    '        return Action(ActionKind.FOLD, f"{role_reason}_fold_to_raise")\n'
    "    if _max_other_bet(snapshot, partner) >= bb * team.fold_to_open_bb - 0.01:\n"
    '        return Action(ActionKind.FOLD, f"{role_reason}_fold_to_open")',
)

cp = Path("config/team/team.json")
cfg = json.loads(cp.read_text(encoding="utf-8-sig"))
cfg["fold_to_open_bb"] = 3.0
cp.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
print("ok config/team/team.json")