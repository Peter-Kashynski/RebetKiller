from pathlib import Path

p = Path("tests/test_aq_seat_calls.py")
s = p.read_text(encoding="utf-8")
imp = "from src.state.seat_state import SeatSnapshot\n"
assert s.count(imp) == 1, f"anchor {s.count(imp)}"
if "hand_state import HandSnapshot" not in s:
    s = s.replace(imp, "from src.state.hand_state import HandSnapshot\n" + imp)
    p.write_text(s, encoding="utf-8", newline="")
    print("import added")
else:
    print("already present")