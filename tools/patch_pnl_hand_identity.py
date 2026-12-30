"""Fix double-counted team hands in the P&L dashboard.

Root cause: _seen_hands keyed on (ts, hand_max_pot), but ts is stamped by each
bot from its own clock at hand_end, so two accounts' copies of the same hand
never share a key. Both copies counted: winner +X, partner -X, net ~0.
"""

from pathlib import Path

p = Path("src/stats/strategy_pnl.py")
s = p.read_text(encoding="utf-8")

old_seen = r'''    # Both team accounts log the shared table; the same hand has the same
    # timestamp and pot in each log. Count it once.
    seen_key = (rec.get("ts"), rec.get("hand_max_pot"))
    if seen_key[0]:
        if seen_key in report._seen_hands:
            return found_default
        report._seen_hands.add(seen_key)

'''
assert s.count(old_seen) == 1, f"seen block {s.count(old_seen)}"
s = s.replace(old_seen, "")

old_san = "    profit_chips, profit_bb = _sanitize_logged_hand_pnl(rec)\n"
assert s.count(old_san) == 1, f"sanitize call {s.count(old_san)}"
s = s.replace(
    old_san,
    '    if rec.get("_merged_accounts"):\n'
    '        profit_chips = float(rec.get("profit_chips") or 0.0)\n'
    '        profit_bb = float(rec.get("profit_bb") or 0.0)\n'
    "    else:\n"
    "        profit_chips, profit_bb = _sanitize_logged_hand_pnl(rec)\n",
)

old_raw = '    raw = rec.get("strategy") or found_default or default_strategy or "unknown"\n'
assert s.count(old_raw) == 1, f"raw line {s.count(old_raw)}"
s = s.replace(
    old_raw,
    "    raw = (\n"
    '        rec.get("strategy")\n'
    '        or rec.get("_resolved_strategy")\n'
    "        or found_default\n"
    "        or default_strategy\n"
    '        or "unknown"\n'
    "    )\n",
)

anchor = "def aggregate_strategy_pnl_paths(\n"
assert s.count(anchor) == 1, f"aggregate anchor {s.count(anchor)}"
helpers = '''HAND_MERGE_WINDOW_S = 8.0


def _hand_identity(rec: dict[str, Any]) -> tuple[str, float | None] | None:
    """What two accounts both know about a hand: its number and its pot."""
    number = rec.get("hand_number")
    if number is None:
        return None
    pot = rec.get("hand_max_pot")
    try:
        pot_key = round(float(pot), 2) if pot is not None else None
    except (TypeError, ValueError):
        pot_key = None
    return (str(number), pot_key)


def _merge_hand_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Fold one hand seen by several accounts into a single summed row."""
    base = dict(rows[0])
    keep: list[dict[str, Any]] = []
    seen_sources: set[str] = set()
    for rec in rows:
        source = str(rec.get("_source") or "")
        if source and source in seen_sources:
            continue
        if source:
            seen_sources.add(source)
        keep.append(rec)
    if len(keep) == 1:
        return base

    chips = 0.0
    bb_total = 0.0
    for rec in keep:
        part_chips, part_bb = _sanitize_logged_hand_pnl(rec)
        chips += part_chips
        bb_total += part_bb
    base["profit_chips"] = chips
    base["profit_bb"] = bb_total
    base["_merged_accounts"] = len(keep)

    stamps = [r["ts"] for r in keep if r.get("ts")]
    if stamps:
        base["ts"] = min(stamps)
    pots = [float(r["hand_max_pot"]) for r in keep if r.get("hand_max_pot") is not None]
    if pots:
        base["hand_max_pot"] = max(pots)
    invested = [
        float(r["hero_invested_chips"])
        for r in keep
        if r.get("hero_invested_chips") is not None
    ]
    if invested:
        base["hero_invested_chips"] = sum(invested)
    base["hero_saw_flop"] = any(bool(r.get("hero_saw_flop")) for r in keep)
    shots = [r["win_screenshot"] for r in keep if r.get("win_screenshot")]
    if shots:
        base["win_screenshot"] = shots[0]
    if any(r.get("dashboard_screenshot") for r in keep):
        base["dashboard_screenshot"] = True
    return base


def _fold_account_copies(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Collapse the same hand logged by two accounts, tolerating clock skew."""
    groups: list[list[dict[str, Any]]] = []
    keys: list[tuple[str, float | None] | None] = []
    for rec in rows:
        key = _hand_identity(rec)
        when = _parse_record_ts(rec)
        target: int | None = None
        if key is not None and when is not None:
            for index, existing in enumerate(keys):
                if existing != key:
                    continue
                other = _parse_record_ts(groups[index][0])
                if other is None:
                    continue
                if abs((when - other).total_seconds()) <= HAND_MERGE_WINDOW_S:
                    target = index
                    break
        if target is None:
            groups.append([rec])
            keys.append(key)
            continue
        groups[target].append(rec)
    return [_merge_hand_rows(group) for group in groups]


'''
s = s.replace(anchor, helpers + anchor)

old_body = r'''    resolved: list[str] = []
    restart_dir = _restart_dir_for_paths(paths)
    day_restart = load_day_restart(restart_dir) if restart_dir is not None else None

    for path in paths:
        if not path.is_file():
            continue
        resolved.append(str(path.resolve()).replace("\\", "/"))
        found_default: str | None = None
        file_records = list(iter_jsonl(path))
        _attach_hand_history_from_hand_end(file_records)
        for rec in file_records:
            found_default = _apply_hand_pnl_record(
                report,
                rec,
                found_default=found_default,
                default_strategy=default_strategy,
                day_restart=day_restart,
            )

'''
assert s.count(old_body) == 1, f"body anchor {s.count(old_body)}"
new_body = r'''    resolved: list[str] = []
    restart_dir = _restart_dir_for_paths(paths)
    day_restart = load_day_restart(restart_dir) if restart_dir is not None else None

    collected: list[dict[str, Any]] = []
    for path in paths:
        if not path.is_file():
            continue
        resolved.append(str(path.resolve()).replace("\\", "/"))
        found_default: str | None = None
        file_records = list(iter_jsonl(path))
        _attach_hand_history_from_hand_end(file_records)
        for rec in file_records:
            if rec.get("event") == "hand_pnl":
                raw = rec.get("strategy") or found_default or default_strategy
                if raw:
                    rec["_resolved_strategy"] = normalize_strategy_for_stats(str(raw))
                rec["_source"] = str(rec.get("source") or path.name)
                collected.append(rec)
                continue
            found_default = _apply_hand_pnl_record(
                report,
                rec,
                found_default=found_default,
                default_strategy=default_strategy,
                day_restart=day_restart,
            )

    # Account logs are read file by file, so the merged stream must be
    # re-sorted before cumulative series and time axes are built.
    collected.sort(
        key=lambda r: (
            _parse_record_ts(r) is None,
            _parse_record_ts(r) or datetime.min.replace(tzinfo=timezone.utc),
        )
    )
    for rec in _fold_account_copies(collected):
        _apply_hand_pnl_record(
            report,
            rec,
            found_default=None,
            default_strategy=default_strategy,
            day_restart=day_restart,
        )

'''
s = s.replace(old_body, new_body)

p.write_text(s, encoding="utf-8", newline="")
print("patched src/stats/strategy_pnl.py")