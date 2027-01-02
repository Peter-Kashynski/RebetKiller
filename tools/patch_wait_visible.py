from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "src" / "main.py"


def sub_once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{label}: expected 1 hit, got {n}")
    return text.replace(old, new)


t = MAIN.read_text(encoding="utf-8")

t = sub_once(
    t,
    "PREFLOP_DEAL_GRACE_S = 5.0\n",
    "PREFLOP_DEAL_GRACE_S = 5.0\n"
    "\n"
    "# Live visibility for silent holds: any gate that blocks an action prints\n"
    "# its reason and how long it has held, at most once a second.\n"
    "_wait_reason: str | None = None\n"
    "_wait_since: float | None = None\n"
    "_wait_printed: float = 0.0\n",
    "wait globals",
)

t = sub_once(
    t,
    "        if top_up_paused:\n            return\n",
    "        if top_up_paused:\n"
    "            if not watch:\n"
    "                print(\"… top_up_paused\")\n"
    "            return\n",
    "top-up hold",
)

t = sub_once(
    t,
    "        action = decide(snap)\n"
    "        if action.kind == ActionKind.NONE:\n"
    "            return\n",
    "        action = decide(snap)\n"
    "        if action.kind == ActionKind.NONE:\n"
    "            global _wait_reason, _wait_since, _wait_printed\n"
    "            now = time.monotonic()\n"
    "            if action.reason != _wait_reason:\n"
    "                _wait_reason = action.reason\n"
    "                _wait_since = now\n"
    "                _wait_printed = 0.0\n"
    "            held = now - (_wait_since if _wait_since is not None else now)\n"
    "            if not watch and now - _wait_printed >= 1.0:\n"
    "                _wait_printed = now\n"
    "                print(f\"… {action.reason} ({held:.1f}s)\")\n"
    "            return\n"
    "        _wait_reason = None\n",
    "wait print",
)

MAIN.write_text(t, encoding="utf-8")
print("instrumented: top_up_paused and NONE reasons now print with elapsed time")
