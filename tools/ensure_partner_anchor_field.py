from pathlib import Path

p = Path("src/state/hand_state.py")
s = p.read_text(encoding="utf-8")
if "partner_anchor" in s:
    print("partner_anchor already present")
    raise SystemExit(0)
anchor = "    preflop_raiser_anchor: str | None = None\n"
assert s.count(anchor) == 1, f"field anchor {s.count(anchor)}"
s = s.replace(
    anchor,
    anchor + "    # Seat of our team partner this frame; None when not seated.\n"
    "    partner_anchor: str | None = None\n",
)
p.write_text(s, encoding="utf-8", newline="")
print("added partner_anchor field")