from pathlib import Path

p = Path(__file__).resolve().parents[1] / "src" / "main.py"
t = p.read_text(encoding="utf-8")


def sub_once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{label}: expected 1 hit, got {n}")
    return text.replace(old, new)


helper = '''

def _append_flop_review(payload: dict, snap: HandSnapshot) -> None:
    """Append one reviewable block for a hand that saw the flop."""
    ts = str(payload.get("ts", ""))
    day = ts[:10] or "unknown"
    path = Path(__file__).resolve().parents[1] / "runs" / "flop_hands" / f"{day}.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    holes = " ".join(snap.hero_hole_cards or []) or "?"
    board = " ".join(snap.board_cards or []) or "-"
    bb = payload.get("profit_bb")
    result = f"{bb:+.2f} bb" if isinstance(bb, (int, float)) else "n/a"
    head = (
        f"[{ts[:19].replace('T', ' ')}] hand {payload.get('hand_number')} | "
        f"{holes} | board {board} | {result}"
    )
    history = str(payload.get("hand_history") or "").strip()
    with path.open("a", encoding="utf-8") as fh:
        fh.write(head + "\\n")
        if history:
            fh.write(f"    {history}\\n")
        fh.write("\\n")
'''

t = sub_once(
    t,
    "PREFLOP_DEAL_GRACE_S = 5.0\n",
    "PREFLOP_DEAL_GRACE_S = 5.0\n" + helper,
    "helper insert",
)

t = sub_once(
    t,
    "                        if log_file:\n"
    "                            log_file.write(json.dumps(pnl_payload) + \"\\n\")\n"
    "                            log_file.flush()\n"
    "                        if compact_end and show_pnl_console:\n",
    "                        if log_file:\n"
    "                            log_file.write(json.dumps(pnl_payload) + \"\\n\")\n"
    "                            log_file.flush()\n"
    "                        if saw_flop:\n"
    "                            try:\n"
    "                                _append_flop_review(pnl_payload, snap)\n"
    "                            except OSError:\n"
    "                                pass\n"
    "                        if compact_end and show_pnl_console:\n",
    "call site",
)

p.write_text(t, encoding="utf-8")
print("flop hands now written to runs\\flop_hands\\<date>.txt")
