from pathlib import Path


def sub(path, old, new):
    p = Path(path)
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    old, new = old.replace("\n", nl), new.replace("\n", nl)
    if s.count(old) != 1:
        raise SystemExit(f"anchor {s.count(old)}x: {old[:50]!r}")
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("ok")


sub("src/team/sync.py", "MAX_AGE_S = 20.0", "MAX_AGE_S = 10.0")

sub(
    "src/team/sync.py",
    "def read_peer(account: str)",
    'def clear(account: str) -> None:\n'
    '    """Drop hero\'s file at hand start so old cards never bleed in."""\n'
    "    if not account:\n"
    "        return\n"
    "    try:\n"
    '        (_DIR / f"{account}.json").unlink(missing_ok=True)\n'
    "    except OSError:\n"
    "        pass\n"
    "\n"
    "\n"
    "def read_peer(account: str)",
)

sub(
    "src/main.py",
    "            if ev.event == \"hand_start\":\n"
    "                preflop_deal_ready_at = time.monotonic() + PREFLOP_DEAL_GRACE_S",
    "            if ev.event == \"hand_start\":\n"
    "                if strategy in TEAM_ACCOUNTS:\n"
    "                    from src.team.sync import clear\n"
    "\n"
    "                    clear(team_cfg.account)\n"
    "                preflop_deal_ready_at = time.monotonic() + PREFLOP_DEAL_GRACE_S",
)