"""Blind-vs-blind team lines: premium flats, non-premium inflates, then folds."""

from pathlib import Path

# --- peer cards must not go stale mid-hand ---
s_sync = Path("src/team/sync.py")
t_sync = s_sync.read_text(encoding="utf-8")
old_age = "MAX_AGE_S = 10.0\n"
assert t_sync.count(old_age) == 1, f"age anchor {t_sync.count(old_age)}"
# A limped preflop can outlast 10s across several seats; the file is cleared at
# hand start, so a longer ceiling cannot leak the previous hand in.
t_sync = t_sync.replace(old_age, "MAX_AGE_S = 30.0\n")
s_sync.write_text(t_sync, encoding="utf-8", newline="")
print("patched src/team/sync.py")

p = Path("src/decision/team_preflop.py")
s = p.read_text(encoding="utf-8")

old_cfg = "    premium_reraise_pct_pot: int = 75\n"
assert s.count(old_cfg) == 1, f"cfg field anchor {s.count(old_cfg)}"
s = s.replace(
    old_cfg,
    old_cfg + "    partner_3bet_pct_pot: int = 50\n",
)

old_load = '            premium_reraise_pct_pot=int(data.get("premium_reraise_pct_pot", 75)),\n'
assert s.count(old_load) == 1, f"cfg load anchor {s.count(old_load)}"
s = s.replace(
    old_load,
    old_load + '            partner_3bet_pct_pot=int(data.get("partner_3bet_pct_pot", 50)),\n',
)

# --- roles: premium flats a stranger open, non-premium 3-bets it ---
old_tail = '''    if raiser == partner.anchor:
        return ("premium" if hero_premium else "aggressor"), "team_premium_3bet"
    return None, "team_third_party_raise"
'''
assert s.count(old_tail) == 1, f"role tail anchor {s.count(old_tail)}"
new_tail = '''    if raiser == partner.anchor:
        return ("premium" if hero_premium else "aggressor"), "team_premium_3bet"
    # A third party has the last raise.
    if hero_premium:
        if _raise_tiers(snapshot, bb) >= 2:
            return "premium", "team_premium_4bet_vs_3bet"
        return "premium", "team_premium_flat_open"
    return "aggressor", "team_aggressor_vs_open"
'''
s = s.replace(old_tail, new_tail)

old_prem = '''    if raiser == partner.anchor:
        bb = infer_bb_size(snapshot) or 0.0
        pct = _reraise_pct_vs_callers(snapshot, partner, bb, team)
        return _raise_pct(snapshot, pct, f"{role_reason}_3bet_{pct}")
'''
assert s.count(old_prem) == 1, f"premium anchor {s.count(old_prem)}"
new_prem = '''    if role_reason == "team_premium_flat_open":
        if _facing_bet(snapshot):
            return Action(ActionKind.CALL, f"{role_reason}_call")
        if _can_check(snapshot):
            return Action(ActionKind.CHECK, f"{role_reason}_check")
        return Action(ActionKind.CALL, f"{role_reason}_call_heuristic")
    if raiser == partner.anchor:
        return _raise_pct(
            snapshot,
            team.partner_3bet_pct_pot,
            f"{role_reason}_3bet_{team.partner_3bet_pct_pot}",
        )
'''
s = s.replace(old_prem, new_prem)

old_agg = '''    if raiser is None:
        return _raise_to_bb(snapshot, bb, team, f"{role_reason}_open_4bb")
    if _partner_at_bb(partner, bb):
'''
assert s.count(old_agg) == 1, f"aggressor anchor {s.count(old_agg)}"
new_agg = '''    if raiser is None:
        return _raise_to_bb(snapshot, bb, team, f"{role_reason}_open_4bb")
    if role_reason == "team_aggressor_vs_open":
        # Second to act with the premium already in: 3-bet. Premium still to
        # act behind: fold and leave it to them.
        if _partner_matched_open(snapshot, partner):
            return _raise_pct(
                snapshot, team.partner_3bet_pct_pot, f"{role_reason}_3bet"
            )
        return Action(ActionKind.FOLD, f"{role_reason}_fold_premium_behind")
    if _partner_at_bb(partner, bb):
'''
s = s.replace(old_agg, new_agg)

helper_anchor = "def _aggressor(\n"
assert s.count(helper_anchor) == 1, f"helper anchor {s.count(helper_anchor)}"
helper = '''def _partner_matched_open(snapshot: HandSnapshot, partner: SeatSnapshot) -> bool:
    """The partner has already called the open, so it is behind us, not ahead."""
    other = _max_other_bet(snapshot, partner)
    if other <= 0.05:
        return False
    return (partner.street_bet or 0.0) >= other - 0.02


'''
s = s.replace(helper_anchor, helper + helper_anchor)

p.write_text(s, encoding="utf-8", newline="")
print("patched src/decision/team_preflop.py")

# --- config key ---
c = Path("config/team/team.json")
j = c.read_text(encoding="utf-8")
old_key = '  "premium_reraise_pct_pot": 75,\n'
assert j.count(old_key) == 1, f"json anchor {j.count(old_key)}"
j = j.replace(old_key, old_key + '  "partner_3bet_pct_pot": 50,\n')
c.write_text(j, encoding="utf-8", newline="")
print("patched config/team/team.json")