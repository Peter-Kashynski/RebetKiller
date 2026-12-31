"""Locate the partner's seat from config/team/team.json."""

from __future__ import annotations

import json

from src.config import ROOT

_TEAM_PATH = ROOT / "config" / "team" / "team.json"
_cache: dict | None = None
_cache_mtime: float = -1.0


def _load() -> dict:
    global _cache, _cache_mtime
    try:
        mtime = _TEAM_PATH.stat().st_mtime
    except OSError:
        return {}
    if _cache is not None and mtime == _cache_mtime:
        return _cache
    try:
        data = json.loads(_TEAM_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    _cache = data
    _cache_mtime = mtime
    return data


def partner_username_for_hero(hero_name: str | None) -> str | None:
    """Configured partner for the account the hero seat belongs to."""
    if not hero_name:
        return None
    accounts = _load().get("accounts")
    if not isinstance(accounts, dict):
        return None
    needle = hero_name.strip().lower()
    for key, entry in accounts.items():
        if not isinstance(entry, dict):
            continue
        names = {str(key).lower(), str(entry.get("username") or "").lower()}
        if needle in names:
            partner = entry.get("partner")
            return str(partner) if partner else None
    return None


def _offset_anchor(snapshot, hero_anchor: str) -> str | None:
    """Configured clockwise offset, for when the DOM does not expose seat names."""
    data = _load()
    try:
        offset = int(data.get("partner_seat_offset") or 0)
    except (TypeError, ValueError):
        return None
    order = data.get("seat_anchors_clockwise")
    if offset <= 0 or not isinstance(order, list) or not order:
        return None
    labels = [str(a) for a in order]
    if hero_anchor not in labels:
        return None
    return labels[(labels.index(hero_anchor) + offset) % len(labels)]


def resolve_partner_anchor(snapshot) -> str | None:
    """Seat anchor of our partner, or None when not seated or not team play.

    Name match first: it survives reseats and a wrong offset. The offset is only
    a fallback for frames where the DOM gave us no seat names.
    """
    hero = next((s for s in snapshot.seats.values() if s.is_hero), None)
    if hero is None:
        return None
    partner = partner_username_for_hero(hero.name)
    if partner:
        needle = partner.lower()
        for anchor, seat in snapshot.seats.items():
            if seat.name and seat.name.strip().lower() == needle:
                return anchor
    return _offset_anchor(snapshot, hero.anchor)