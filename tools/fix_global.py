from pathlib import Path

p = Path(__file__).resolve().parents[1] / "src" / "main.py"
t = p.read_text(encoding="utf-8")
old = (
    "        if action_key == last_action_key:\n"
    "            global _wait_reason, _wait_since, _wait_printed\n"
    "            now = time.monotonic()\n"
)
new = (
    "        if action_key == last_action_key:\n"
    "            now = time.monotonic()\n"
)
assert t.count(old) == 1, f"hits: {t.count(old)}"
p.write_text(t.replace(old, new), encoding="utf-8")
print("duplicate global removed")
