#!/usr/bin/env python3
"""Print human-readable hand histories from a RebetKiller JSONL watch log."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _load_records(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                print(f"{path}:{lineno}: skip invalid JSON ({e})", file=sys.stderr)
    return rows


def _format_hand_end(rec: dict[str, Any]) -> str:
    n = rec.get("hand_number")
    header = f"=== Hand {n} (end) ===" if n is not None else "=== Hand (end) ==="
    history = rec.get("action_line")
    if history:
        return f"{header}\n{history}\n"
    holes = rec.get("hero_hole_cards") or []
    board = rec.get("board_cards") or []
    pot = rec.get("pot")
    parts = [header]
    if holes:
        parts.append(f"Hero: {' '.join(holes)}")
    if board:
        parts.append(f"Board: {' '.join(board)}")
    if pot is not None:
        parts.append(f"Final pot: {pot}")
    return "\n".join(parts) + "\n"


def summarize(records: list[dict[str, Any]], *, last_n: int | None = None) -> str:
    hand_blocks: list[str] = []
    current_lines: list[str] = []
    current_n: int | None = None

    for rec in records:
        ev = rec.get("event")
        if ev == "hand_start":
            n = rec.get("hand_number")
            holes = rec.get("hero_hole_cards") or []
            note = rec.get("action_line") or ""
            current_n = n
            line = f"--- Hand {n} start --- Hero: {' '.join(holes) if holes else '?'}"
            if note:
                line += f"\n  {note}"
            current_lines = [line]
        elif ev == "street_action_complete":
            text = rec.get("action_line") or ""
            if text.strip():
                block = text.strip()
                pot = rec.get("pot")
                if pot is not None:
                    block += f"\n→ pot {pot:g}"
                current_lines.append(block)
        elif ev == "hand_end":
            if rec.get("action_line") and "\n" in (rec.get("action_line") or ""):
                hand_blocks.append(_format_hand_end(rec))
            elif current_lines:
                n = rec.get("hand_number", current_n)
                hand_blocks.append(
                    f"=== Hand {n} ===\n" + "\n\n".join(current_lines) + "\n"
                )
            else:
                hand_blocks.append(_format_hand_end(rec))
            current_lines = []
            current_n = None

    if current_lines:
        hand_blocks.append(
            f"=== Hand {current_n} (in progress) ===\n"
            + "\n\n".join(current_lines)
            + "\n"
        )

    if last_n is not None and last_n > 0:
        hand_blocks = hand_blocks[-last_n:]

    return "\n".join(hand_blocks) if hand_blocks else "(no hands found in log)\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Summarize poker hands from a RebetKiller --log JSONL file."
    )
    parser.add_argument("log", type=Path, help="JSONL path from --log runs/....jsonl")
    parser.add_argument(
        "--last",
        type=int,
        metavar="N",
        help="Only print the last N completed / in-progress hands.",
    )
    args = parser.parse_args(argv)
    if not args.log.is_file():
        print(f"Not found: {args.log}", file=sys.stderr)
        return 1
    text = summarize(_load_records(args.log), last_n=args.last)
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())