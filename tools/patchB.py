import json
from pathlib import Path


def sub(path, old, new):
    p = Path(path)
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    old, new = old.replace("\n", nl), new.replace("\n", nl)
    if s.count(old) != 1:
        raise SystemExit(f"anchor {s.count(old)}x: {old[:50]!r}")
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("ok")


M = "src/decision/team_preflop.py"

sub(M, "    blocked_pair_odds: float = 25.0", "    blocked_pair_odds: float = 25.0\n    blocked_draw_multiplier: float = 1.0")

sub(
    M,
    '            blocked_pair_odds=float(data.get("blocked_pair_odds", 25.0)),',
    '            blocked_pair_odds=float(data.get("blocked_pair_odds", 25.0)),\n'
    '            blocked_draw_multiplier=float(data.get("blocked_draw_multiplier", 1.0)),',
)

sub(
    M,
    "def _role_for_hand(",
    "def _has_five_run(ranks: set[int]) -> bool:\n"
    "    for low in range(2, 11):\n"
    "        if all(x in ranks for x in range(low, low + 5)):\n"
    "            return True\n"
    "    return all(x in ranks for x in (14, 2, 3, 4, 5))\n"
    "\n"
    "\n"
    "def _straight_out_ranks(hole: list[str], board: list[str]) -> set[int]:\n"
    '    """Ranks that complete a straight with what is already visible."""\n'
    "    from src.poker.hand_strength import card_rank\n\n"
    "    have = {card_rank(c) for c in hole} | {card_rank(c) for c in board}\n"
    "    have.discard(None)\n"
    "    outs: set[int] = set()\n"
    "    for rank in range(2, 15):\n"
    "        if rank in have:\n"
    "            continue\n"
    "        if _has_five_run(have | {rank}):\n"
    "            outs.add(rank)\n"
    "    return outs\n"
    "\n"
    "\n"
    "def _dead_outs(hole: list[str], board: list[str], peer: list[str]) -> int:\n"
    '    """Partner cards sitting on hero\'s live draw outs."""\n'
    "    from src.poker.hand_strength import card_rank\n\n"
    "    board_ranks = {card_rank(c) for c in board}\n"
    "    board_suits = [c.strip()[-1:].lower() for c in board]\n"
    "    hole_suits = [c.strip()[-1:].lower() for c in hole]\n"
    "    hole_ranks = {card_rank(c) for c in hole}\n"
    "    flush_draw = any(\n"
    "        hole_suits.count(s) >= 2 and board_suits.count(s) == 2 for s in set(hole_suits)\n"
    "    )\n"
    "    straight_ranks = _straight_out_ranks(hole, board)\n"
    "    dead = 0\n"
    "    for card in peer:\n"
    "        rank = card_rank(card)\n"
    "        suit = card.strip()[-1:].lower()\n"
    "        if (\n"
    "            flush_draw\n"
    "            and suit in hole_suits\n"
    "            and rank not in board_ranks\n"
    "            and rank not in hole_ranks\n"
    "        ):\n"
    "            dead += 1\n"
    "            continue\n"
    "        if rank in straight_ranks:\n"
    "            dead += 1\n"
    "            continue\n"
    "        if rank in hole_ranks or rank in board_ranks:\n"
    "            dead += 1\n"
    "    return dead\n"
    "\n"
    "\n"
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
    "def _draw_blocked_override(\n"
    "    snapshot: HandSnapshot, peer: list[str] | None, team: TeamConfig\n"
    ") -> Action | None:\n"
    '    """Corrected draw odds when the partner holds hero\'s outs. None = normal rules."""\n'
    '    if snapshot.street not in ("flop", "turn") or peer is None:\n'
    "        return None\n"
    "    hole, board = snapshot.hero_hole_cards, snapshot.board_cards\n"
    "    if len(hole) < 2 or not board:\n"
    "        return None\n"
    "    to_call = snapshot.to_call or 0.0\n"
    "    if to_call <= 0.01:\n"
    "        return None\n"
    "    from src.decision import pairs_ak_strategy as pa\n"
    "    from src.strategy.pairs_ak_ranges import SPEC_DRAW_ODDS_STRICTNESS\n\n"
    '    outs_fn = getattr(pa, "speculative_combo_draw_outs", None)\n'
    "    if outs_fn is None:\n"
    "        return None\n"
    "    outs = outs_fn(hole_cards=hole, board_cards=board)\n"
    "    cards_to_come = 2 if len(board) == 3 else 1\n"
    '    boat_fn = getattr(pa, "river_boat_outs", None)\n'
    "    if boat_fn is not None:\n"
    "        outs += boat_fn(hole_cards=hole, board_cards=board)\n"
    "    if outs <= 0:\n"
    "        return None\n"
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
    '    return Action(ActionKind.FOLD, f"team_draw_blocked_{outs}to{effective}")\n'
    "\n"
    "\n"
    "def _role_for_hand(",
)

sub(
    M,
    "                return special",
    "                return special\n"
    "            draw = _draw_blocked_override(snapshot, peer, team)\n"
    "            if draw is not None:\n"
    "                return draw",
)

cp = Path("config/team/team.json")
cfg = json.loads(cp.read_text(encoding="utf-8-sig"))
cfg["blocked_draw_multiplier"] = 1.0
cp.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
print("ok config")