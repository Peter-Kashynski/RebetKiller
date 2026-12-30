from pathlib import Path

src = Path("src/stats/win_screenshot.py")
s = src.read_text(encoding="utf-8")
anchor = "    labels = {lbl.upper() for lbl in snap.action_labels}\n"
assert s.count(anchor) == 1, f"labels anchor {s.count(anchor)}"
s = s.replace(anchor, "    if snap.hero_to_act:\n        return True\n" + anchor)
s = s.replace(
    '"""Facing a bet or raise',
    '"""Live action pending - a bet or raise to face, or the hero still to act',
    1,
)
src.write_text(s, encoding="utf-8", newline="")

t = Path("tests/test_hand_showdown_capture.py")
ts = t.read_text(encoding="utf-8")
anchor2 = "def test_river_facing_call_not_showdown_frame():\n"
assert ts.count(anchor2) == 1, f"test anchor {ts.count(anchor2)}"
new_test = '''def test_river_hero_check_option_not_capture_ready():
    """Board complete, hero still holding check/fold - not the showdown frame."""
    seats = {
        "2": SeatSnapshot(
            anchor="2", occupied=True, hole_cards=["Ac", "As"], is_hero=True
        ),
        "4": SeatSnapshot(anchor="4", occupied=True, hole_cards=["Kh", "Kc"]),
    }
    live = _snap(
        opponent_hole_cards=["Kh", "Kc"],
        seats=seats,
        hero_to_act=True,
        action_labels=["CHECK", "FOLD"],
        check_call_mode="check",
    )
    assert river_showdown_both_hands_visible(live)
    assert not dashboard_showdown_capture_ready(live)
    assert not showdown_frame_ready(live)
    assert not table_showdown_frame_ready(live)
    assert not observer_showdown_capture_ready(live)

    settled = _snap(
        opponent_hole_cards=["Kh", "Kc"],
        seats=seats,
        hero_to_act=False,
        action_labels=["CHECK", "FOLD"],
        check_call_mode="check",
    )
    assert dashboard_showdown_capture_ready(settled)
    assert showdown_frame_ready(settled)


'''
t.write_text(ts.replace(anchor2, new_test + anchor2), encoding="utf-8", newline="")
print("patched")
