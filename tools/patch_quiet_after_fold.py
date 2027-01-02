from pathlib import Path

p = Path(__file__).resolve().parents[1] / "src" / "main.py"
t = p.read_text(encoding="utf-8")


def sub_once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{label}: expected 1 hit, got {n}")
    return text.replace(old, new)


t = sub_once(
    t,
    "        elif compact_console:\n"
    "            holes = \" \".join(snap.hero_hole_cards) if snap.hero_hole_cards else \"?\"\n",
    "        elif compact_console and not snap.hero_folded:\n"
    "            holes = \" \".join(snap.hero_hole_cards) if snap.hero_hole_cards else \"?\"\n",
    "decision print",
)

t = sub_once(
    t,
    "                if print_events or console_hand_postflop or not is_preflop_spot(snap):\n"
    "                    print(click_line)\n",
    "                if (\n"
    "                    print_events\n"
    "                    or console_hand_postflop\n"
    "                    or not is_preflop_spot(snap)\n"
    "                ) and not snap.hero_folded:\n"
    "                    print(click_line)\n",
    "click print",
)

p.write_text(t, encoding="utf-8")
print("action lines suppressed once hero_folded")
