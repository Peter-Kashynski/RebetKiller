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

sub(
    M,
    "def _draw_blocked_override(\n",
    "def _hit_probability(cards_to_come: int, outs: int, unseen: int) -> float:\n"
    '    """Chance of hitting at least one out over the remaining cards."""\n'
    "    if outs <= 0 or unseen <= 0 or cards_to_come <= 0:\n"
    "        return 0.0\n"
    "    miss = 1.0\n"
    "    for i in range(cards_to_come):\n"
    "        remaining = unseen - i\n"
    "        if remaining <= 0:\n"
    "            break\n"
    "        miss *= max(0.0, (remaining - outs) / remaining)\n"
    "    return 1.0 - miss\n"
    "\n"
    "\n"
    "def _draw_blocked_override(\n",
)

sub(
    M,
    "    if _dead_outs(hole, board, peer) <= 0:\n"
    "        return None\n"
    "    p = prob_fn(cards_to_come=cards_to_come, outs=outs)\n"
    "    if p <= 0.0:\n"
    "        return None\n"
    "    pool = pa._implied_win_pool(snapshot, to_call)\n"
    "    need = (to_call / p) * SPEC_DRAW_ODDS_STRICTNESS * team.blocked_draw_multiplier\n"
    "    if pool + 0.05 >= need:\n"
    "        return None\n"
    '    return Action(ActionKind.FOLD, f"team_draw_blocked_{outs}outs")',
    "    dead = _dead_outs(hole, board, peer)\n"
    "    if dead <= 0:\n"
    "        return None\n"
    "    unseen = (47 if len(board) == 3 else 46) - dead\n"
    "    effective = max(0, outs - dead)\n"
    "    p = _hit_probability(cards_to_come, effective, unseen)\n"
    "    if p <= 0.0:\n"
    '        return Action(ActionKind.FOLD, f"team_draw_blocked_{outs}to{effective}")\n'
    "    pool = pa._implied_win_pool(snapshot, to_call)\n"
    "    need = (to_call / p) * SPEC_DRAW_ODDS_STRICTNESS * team.blocked_draw_multiplier\n"
    "    if pool + 0.05 >= need:\n"
    "        return None\n"
    '    return Action(ActionKind.FOLD, f"team_draw_blocked_{outs}to{effective}")',
)

cp = Path("config/team/team.json")
cfg = json.loads(cp.read_text(encoding="utf-8-sig"))
cfg["blocked_draw_multiplier"] = 1.0
cp.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
print("ok config/team/team.json")