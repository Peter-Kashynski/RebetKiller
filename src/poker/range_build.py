"""Build canonical preflop hand keys (AKs, TT, …) for chart ranges."""

from __future__ import annotations

RANKS = "23456789TJQKA"


def _ix(rank: str) -> int:
    if len(rank) != 1 or rank not in RANKS:
        raise ValueError(f"bad rank: {rank!r}")
    return RANKS.index(rank)


def pairs_at_least(low: str) -> frozenset[str]:
    i = _ix(low)
    return frozenset(f"{RANKS[j]}{RANKS[j]}" for j in range(i, 13))


def pairs_between(low: str, high: str) -> frozenset[str]:
    lo, hi = _ix(low), _ix(high)
    if lo > hi:
        lo, hi = hi, lo
    return frozenset(f"{RANKS[j]}{RANKS[j]}" for j in range(lo, hi + 1))


def all_pairs() -> frozenset[str]:
    return pairs_at_least("2")


def suited_aces() -> frozenset[str]:
    return frozenset(f"A{r}s" for r in RANKS[:-1])


def ace_blockers_suited() -> frozenset[str]:
    """A5s–A2s (3-bet bluff blockers on PDF charts)."""
    return frozenset({"A5s", "A4s", "A3s", "A2s"})


def suited_high_low(high: str, low_min: str, *, high_is_ace: bool = False) -> frozenset[str]:
    hi = _ix(high) if not high_is_ace else 12
    lo = _ix(low_min)
    out: set[str] = set()
    for j in range(lo, hi):
        r = RANKS[j]
        if r == high:
            continue
        out.add(f"{high}{r}s")
    return frozenset(out)


def suited_connectors_down_to(low_conn: str) -> frozenset[str]:
    """T9s, 98s, … down through low_conn (e.g. 54s)."""
    end = _ix(low_conn)
    out: set[str] = set()
    for j in range(end, 12):
        out.add(f"{RANKS[j + 1]}{RANKS[j]}s")
    return frozenset(out)


def suited_connectors_at_least(low_rank: str) -> frozenset[str]:
    """Suited connectors from low_rank–(low_rank+1)s up through AKs (e.g. low_rank 4 → 54s+)."""
    start = _ix(low_rank)
    out: set[str] = set()
    for j in range(start, 12):
        out.add(f"{RANKS[j + 1]}{RANKS[j]}s")
    return frozenset(out)


def offsuit_connectors_at_least(low_rank: str) -> frozenset[str]:
    """Offsuit connectors from low_rank–(low_rank+1)o up through AKo (e.g. low_rank 4 → 54o+)."""
    start = _ix(low_rank)
    out: set[str] = set()
    for j in range(start, 12):
        out.add(f"{RANKS[j + 1]}{RANKS[j]}o")
    return frozenset(out)


def suited_one_gappers_at_least_hand(high_rank: str, low_rank: str) -> frozenset[str]:
    """Suited one-gappers at least as strong as high_rank–low_rank (e.g. QTs → QTs, KTs, AQs)."""
    need_hi = _ix(high_rank)
    need_lo = _ix(low_rank)
    out: set[str] = set()
    for j in range(11):
        hi_i = j + 2
        lo_i = j
        if hi_i > need_hi:
            out.add(f"{RANKS[hi_i]}{RANKS[lo_i]}s")
            continue
        if hi_i == need_hi and lo_i >= need_lo:
            out.add(f"{RANKS[hi_i]}{RANKS[lo_i]}s")
    return frozenset(out)


def offsuit_high_low(high: str, low_min: str, low_max: str | None = None) -> frozenset[str]:
    hi = _ix(high)
    lo_min_i = _ix(low_min)
    lo_max_i = hi if low_max is None else _ix(low_max)
    out: set[str] = set()
    for j in range(lo_min_i, lo_max_i + 1):
        if j == hi:
            continue
        out.add(f"{high}{RANKS[j]}o")
    return frozenset(out)


def union(*sets: frozenset[str]) -> frozenset[str]:
    out: set[str] = set()
    for s in sets:
        out |= set(s)
    return frozenset(out)


def all_broadway_combos() -> frozenset[str]:
    """Every suited/offsuit combo and pair with both ranks T or higher."""
    broad = RANKS[8:]
    out: set[str] = set()
    for i, r1 in enumerate(broad):
        for r2 in broad:
            i1, i2 = _ix(r1), _ix(r2)
            if i1 == i2:
                out.add(f"{r1}{r2}")
                continue
            hi, lo = (r1, r2) if i1 > i2 else (r2, r1)
            out.add(f"{hi}{lo}s")
            out.add(f"{hi}{lo}o")
    return frozenset(out)