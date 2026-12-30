"""Dump one hand by positional index (same numbering as review_folds.py)."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    path = Path(argv[1])
    want = int(argv[2])
    idx = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if rec.get("event") == "hand_start":
            idx += 1
        if idx != want:
            continue
        snap = rec.get("snapshot") or {}
        bits = [rec.get("event") or "decision", snap.get("street") or rec.get("street")]
        if rec.get("ts"):
            bits.append(rec["ts"])
        if rec.get("decision"):
            bits.append(rec["decision"] + " " + str(rec.get("reason")))
        if rec.get("profit_bb") is not None:
            bits.append(f"profit {rec['profit_bb']:+.1f} bb")
        if rec.get("hand_max_pot") is not None:
            bits.append(f"max pot {rec['hand_max_pot']}")
        holes = rec.get("hero_hole_cards") or snap.get("hero_hole_cards")
        if holes:
            bits.append("holes " + " ".join(holes))
        board = rec.get("board_cards") or snap.get("board_cards")
        if board:
            bits.append("board " + " ".join(board))
        print(" | ".join(b for b in bits if b))
        if rec.get("action_line"):
            print("  history:", rec["action_line"].replace("\n", " / "))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
