from pathlib import Path

p = Path("src/decision/team_preflop.py")
s = p.read_text(encoding="utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
old = (
    'def _dead_outs(hole: list[str], board: list[str], peer: list[str]) -> int:\n'
    '    """Partner cards sitting on hero\'s live draw outs."""\n'
    "    from src.poker.hand_strength import card_rank\n\n"
    "    board_ranks = {card_rank(c) for c in board}\n"
    "    board_suits = [c.strip()[-1:].lower() for c in board]\n"
    "    hole_suits = [c.strip()[-1:].lower() for c in hole]\n"
    "    hole_ranks = [card_rank(c) for c in hole]\n"
    "    flush_draw = any(\n"
    "        hole_suits.count(s) >= 2 and board_suits.count(s) == 2 for s in set(hole_suits)\n"
    "    )\n"
    "    dead = 0\n"
    "    for card in peer:\n"
    "        rank = card_rank(card)\n"
    "        suit = card.strip()[-1:].lower()\n"
    "        if flush_draw and suit in hole_suits and rank not in board_ranks:\n"
    "            dead += 1\n"
    "            continue\n"
    "        if rank in hole_ranks or rank in board_ranks:\n"
    "            dead += 1\n"
    "    return dead"
).replace("\n", nl)
new = (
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
    'def _dead_outs(hole: list[str], board: list[str], peer: list[str]) -> int:\n'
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
    "    return dead"
).replace("\n", nl)
if s.count(old) != 1:
    raise SystemExit(f"anchor {s.count(old)}x")
p.write_text(s.replace(old, new, 1), encoding="utf-8")
print("ok")