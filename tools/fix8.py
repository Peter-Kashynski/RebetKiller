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

sub(
    M,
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
    "    return dead",
    "_SUITS = \"cdhs\"\n"
    "_RANK_CHARS = \"23456789TJQKA\"\n"
    "\n"
    "\n"
    "def _rank_char(rank: int) -> str:\n"
    "    return _RANK_CHARS[rank - 2]\n"
    "\n"
    "\n"
    "def _out_cards(hole: list[str], board: list[str]) -> set[str]:\n"
    '    """Exact cards that improve hero\'s draw, as lower-case codes."""\n'
    "    from src.poker.hand_strength import card_rank\n\n"
    "    visible = {c.strip().lower() for c in hole + board}\n"
    "    hole_suits = [c.strip()[-1:].lower() for c in hole]\n"
    "    board_suits = [c.strip()[-1:].lower() for c in board]\n"
    "    out: set[str] = set()\n"
    "\n"
    "    def add_ranks(ranks: set[int]) -> None:\n"
    "        for rank in ranks:\n"
    "            for suit in _SUITS:\n"
    "                card = _rank_char(rank) + suit\n"
    "                if card not in visible:\n"
    "                    out.add(card)\n"
    "\n"
    "    for suit in set(hole_suits):\n"
    "        if hole_suits.count(suit) >= 2 and board_suits.count(suit) == 2:\n"
    "            for rank in range(2, 15):\n"
    "                card = _rank_char(rank) + suit\n"
    "                if card not in visible:\n"
    "                    out.add(card)\n"
    "\n"
    "    add_ranks(_straight_out_ranks(hole, board))\n"
    "\n"
    "    hole_ranks = {card_rank(c) for c in hole}\n"
    "    hole_ranks.discard(None)\n"
    "    if len(hole) == 2 and len(hole_ranks) == 1:\n"
    "        boat = set(hole_ranks) | {card_rank(c) for c in board if card_rank(c)}\n"
    "        add_ranks(boat)\n"
    "\n"
    "    return out\n"
    "\n"
    "\n"
    "def _dead_outs(hole: list[str], board: list[str], peer: list[str]) -> int:\n"
    '    """Partner cards sitting on hero\'s live out cards."""\n'
    "    peer_cards = {c.strip().lower() for c in peer}\n"
    "    return len(_out_cards(hole, board) & peer_cards)",
)

sub(
    M,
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
    "        return None",
    "    outs_set = _out_cards(hole, board)\n"
    "    if not outs_set:\n"
    "        return None\n"
    "    cards_to_come = 2 if len(board) == 3 else 1\n"
    "    dead = len(outs_set & {c.strip().lower() for c in peer})\n"
    "    if dead <= 0:\n"
    "        return None\n"
    "    outs = len(outs_set)",
)