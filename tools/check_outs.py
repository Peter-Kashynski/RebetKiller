import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.poker.hand_eval import speculative_clean_draw_outs, speculative_combo_draw_outs

cases = [
    ("Jh 8s on 10h Qh As 7s", ["Jh", "8s"], ["10h", "Qh", "As", "7s"], 4, 8),
    ("Jh 8s on 10h Qh As 7c", ["Jh", "8s"], ["10h", "Qh", "As", "7c"], 6, 8),
    ("Kh 9h on 10h Qh As 7s", ["Kh", "9h"], ["10h", "Qh", "As", "7s"], 11, 13),
    ("9h 8h on 10h Jh 2c", ["9h", "8h"], ["10h", "Jh", "2c"], 15, 15),
]
bad = 0
for label, hole, board, want_clean, want_raw in cases:
    clean = speculative_clean_draw_outs(hole_cards=hole, board_cards=board)
    raw = speculative_combo_draw_outs(hole_cards=hole, board_cards=board)
    ok = clean == want_clean and raw == want_raw
    bad += 0 if ok else 1
    print(f"{'OK ' if ok else 'BAD'} {label}: clean={clean} want={want_clean} raw={raw} want={want_raw}")
print("all good" if not bad else f"{bad} wrong")