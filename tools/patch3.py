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


M = "src/decision/team_preflop.py"

sub(
    M,
    '    if raiser is None:\n'
    "        return _raise_to_bb(snapshot, bb, team, f\"{role_reason}_open_4bb\")\n"
    '    return _raise_pct(snapshot, team.squeeze_pct_pot, f"{role_reason}_squeeze_{raiser}")',
    "    if raiser is None:\n"
    "        return _raise_to_bb(snapshot, bb, team, f\"{role_reason}_open_4bb\")\n"
    "    if _partner_at_bb(partner, bb):\n"
    '        return Action(ActionKind.FOLD, f"{role_reason}_fold_to_raise")\n'
    '    return _raise_pct(snapshot, team.squeeze_pct_pot, f"{role_reason}_squeeze_{raiser}")',
)

sub(
    M,
    '    return _fallback(snapshot, fallback, f"{role_reason}_third_party_{raiser}")',
    '    return _raise_pct(snapshot, team.premium_reraise_pct_pot, f"{role_reason}_3bet_75_over_raise")',
)