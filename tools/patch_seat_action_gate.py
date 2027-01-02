from pathlib import Path

p = Path(__file__).resolve().parents[1] / "src" / "main.py"
t = p.read_text(encoding="utf-8")
old = (
    "            if (\n"
    "                not watch\n"
    "                and not print_events\n"
    "                and ev.event == \"seat_action\"\n"
    "                and not snap.hero_folded\n"
    "            ):\n"
)
new = (
    "            if (\n"
    "                not watch\n"
    "                and not print_events\n"
    "                and ev.event == \"seat_action\"\n"
    "                and not snap.hero_folded\n"
    "                and len(snap.hero_hole_cards) >= 2\n"
    "            ):\n"
)
assert t.count(old) == 1, f"hits: {t.count(old)}"
p.write_text(t.replace(old, new), encoding="utf-8")
print("seat actions only print while hero has cards")
