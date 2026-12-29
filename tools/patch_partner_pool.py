import pathlib
p = pathlib.Path("src/decision/team_preflop.py")
s = p.read_text(encoding="utf-8")
edits = []

edits.append((
 "from dataclasses import dataclass\n",
 "from dataclasses import dataclass, replace\n",
))

edits.append((
 "\n\ndef _draw_blocked_override(",
 '''
def _without_partner_stack(snapshot: HandSnapshot, partner_anchor: str) -> HandSnapshot:
    """Copy with the partner's stack zeroed — their chips are not winnable."""
    seat = snapshot.seats.get(partner_anchor)
    if seat is None or not seat.stack:
        return snapshot
    seats = dict(snapshot.seats)
    seats[partner_anchor] = replace(seat, stack=0.0)
    return replace(snapshot, seats=seats)


def _set_odds_partner_blocked(
    snapshot: HandSnapshot, peer: list[str] | None, team: TeamConfig, action: Action
) -> Action | None:
    """Set-odds call whose set outs the partner holds: refold at the reduced odds."""
    if peer is None or action.kind != ActionKind.CALL:
        return None
    if "call_set_odds" not in action.reason:
        return None
    hole = snapshot.hero_hole_cards
    key = hole_cards_key(hole)
    if not key or len(key) != 2 or key[0] != key[1]:
        return None
    from src.poker.hand_eval import clean_set_mine_outs

    total = clean_set_mine_outs(hole_cards=hole, board_cards=snapshot.board_cards)
    if total <= 0:
        return None
    visible = {c.strip().lower() for c in hole + snapshot.board_cards}
    peer_cards = {c.strip().lower() for c in peer}
    rank_char = key[0].lower()
    live = sum(
        1
        for suit in _SUITS
        if (rank_char + suit) not in visible
        and (rank_char + suit) not in peer_cards
    )
    if live >= total:
        return None
    if live <= 0:
        return Action(ActionKind.FOLD, f"team_set_odds_blocked_{key}")
    from src.decision.pairs_ak_strategy import _implied_win_pool

    to_call = snapshot.to_call or 0.0
    need = to_call * team.blocked_pair_odds * (total / live)
    if need <= _implied_win_pool(snapshot, to_call) + 0.05:
        return None
    return Action(ActionKind.FOLD, f"team_set_odds_blocked_{key}")


def _draw_blocked_override(''',
))

edits.append((
 '''    if not is_preflop_spot(snapshot):
        post_partner = _partner_seat(snapshot, team)
        if post_partner is not None and not post_partner.folded and peer is not None:
            special = _postflop_qq_vs_ak(snapshot, peer)
            if special is not None:
                return special
            draw = _draw_blocked_override(snapshot, peer, team)
            if draw is not None:
                return draw
        return _fallback(snapshot, fallback, "team_postflop")
''',
 '''    if not is_preflop_spot(snapshot):
        post_partner = _partner_seat(snapshot, team)
        if post_partner is not None and not post_partner.folded:
            pool_snap = _without_partner_stack(snapshot, post_partner.anchor)
            if peer is not None:
                special = _postflop_qq_vs_ak(pool_snap, peer)
                if special is not None:
                    return special
                draw = _draw_blocked_override(pool_snap, peer, team)
                if draw is not None:
                    return draw
            action = _fallback(pool_snap, fallback, "team_postflop")
            blocked = _set_odds_partner_blocked(pool_snap, peer, team, action)
            return blocked if blocked is not None else action
        return _fallback(snapshot, fallback, "team_postflop")
''',
))

for old, new in edits:
    n = s.count(old)
    print("count", n, "->", old.strip().splitlines()[0][:60])
    if n != 1:
        raise SystemExit("anchor count %d for %r" % (n, old[:50]))
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8", newline="\n")
print("written", len(s))
