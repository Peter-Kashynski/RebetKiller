"""List preflop folds with the board that followed, so bad ones stand out."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

_BOARD_LINE = re.compile(r"^Board: (.+)$", re.M)


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("usage: review_folds.py <log.jsonl> [last_n_hands]")
        return 2
    path = Path(argv[1])
    limit = int(argv[2]) if len(argv) > 2 else 300

    hands: list[dict] = []
    cur: dict | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        snap = rec.get("snapshot") or {}
        event = rec.get("event")
        if event == "hand_start":
            cur = {
                "holes": list(rec.get("hero_hole_cards") or []),
                "board": [],
                "fold_reason": None,
                "fold_street": None,
                "max_pot": None,
                "profit_bb": None,
            }
            hands.append(cur)
            continue
        if cur is None:
            continue
        holes = rec.get("hero_hole_cards") or snap.get("hero_hole_cards") or []
        if len(holes) >= 2 and not cur["holes"]:
            cur["holes"] = list(holes)
        board = rec.get("board_cards") or snap.get("board_cards") or []
        if len(board) > len(cur["board"]):
            cur["board"] = list(board)
        if event == "hand_end":
            match = _BOARD_LINE.search(rec.get("action_line") or "")
            if match:
                parsed = match.group(1).split()
                if len(parsed) > len(cur["board"]):
                    cur["board"] = parsed
        if rec.get("decision") == "fold" and cur["fold_reason"] is None:
            cur["fold_reason"] = rec.get("reason")
            cur["fold_street"] = snap.get("street")
        if event == "hand_pnl":
            cur["max_pot"] = rec.get("hand_max_pot")
            cur["profit_bb"] = rec.get("profit_bb")

    rows = [
        (i, h)
        for i, h in enumerate(hands, start=1)
        if h["fold_street"] == "preflop" and h["holes"]
    ]
    rows = rows[-limit:]
    full = [(i, h) for i, h in rows if len(h["board"]) >= 5]
    print(f"{path.name}: {len(hands)} hands, {len(rows)} preflop folds, "
          f"{len(full)} saw a full board\n")

    for i, h in full:
        pot = f"{h['max_pot']:.2f}" if h["max_pot"] is not None else "?"
        bb = f"{h['profit_bb']:+.1f}" if h["profit_bb"] is not None else "?"
        print(
            f"hand {i:>4} | {' '.join(h['holes'])} | folded ({h['fold_reason']}) "
            f"| board {' '.join(h['board'])} | pot {pot} | hero {bb} bb"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
