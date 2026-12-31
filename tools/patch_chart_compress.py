"""Compress idle stretches on the daily chart so quiet hours take no width."""

from pathlib import Path

p = Path("tools/dashboard.py")
s = p.read_text(encoding="utf-8")

const_anchor = "PAD_L, PAD_R, PAD_T, PAD_B = 58, 14, 12, 26\n"
assert s.count(const_anchor) == 1, f"const anchor {s.count(const_anchor)}"
s = s.replace(
    const_anchor,
    const_anchor + "# Width units charged for a quiet stretch, whatever its real length.\nIDLE_COST = 20.0\n",
)

start_marker = "def chart(day: dict) -> str:\n"
assert s.count(start_marker) == 1, f"chart start {s.count(start_marker)}"
start = s.index(start_marker)
end_marker = '    return "".join(parts)\n'
assert s.count(end_marker) == 1, f"chart end {s.count(end_marker)}"
end = s.index(end_marker) + len(end_marker)

new_chart = '''def _compress_units(
    minutes_seq: list[int], tail: int, idle: float = IDLE_COST
) -> tuple[list[float], float]:
    """Map hand minutes onto an axis where any gap costs at most `idle`."""
    units: list[float] = []
    cursor = 0.0
    previous: int | None = None
    for minute in minutes_seq:
        if previous is not None:
            cursor += min(minute - previous, idle)
        units.append(cursor)
        previous = minute
    if tail > 0:
        cursor += min(tail, idle)
    return units, max(cursor, 1.0)


def chart(day: dict) -> str:
    values = day.get("cumulative_bb") or []
    times = day.get("times") or []
    start = minutes(day.get("time_start"))
    end = minutes(day.get("time_end"))
    if not values or start is None or end is None:
        return '<p class="empty">no timed hands</p>'

    by_minute: dict[int, float] = {}
    pairs = [(minutes(stamp), value) for stamp, value in zip(times, values)]
    for minute, value in sorted(
        (pair for pair in pairs if pair[0] is not None), key=lambda pair: pair[0]
    ):
        by_minute[minute] = value
    items = sorted(by_minute.items())
    if not items:
        return '<p class="empty">no timed hands</p>'

    tail = max(0, end - items[-1][0])
    xs, span = _compress_units([minute for minute, _ in items], tail)

    lo = min(0.0, min(values))
    hi = max(0.0, max(values))
    if hi - lo < 8:
        lo -= 4
        hi += 4
    lo, hi = lo - 1, hi + 1
    y_span = hi - lo

    plot_w = W - PAD_L - PAD_R
    plot_h = H - PAD_T - PAD_B

    def x_for(unit: float) -> float:
        return PAD_L + (unit / span) * plot_w

    def y_for(value: float) -> float:
        return PAD_T + plot_h - (value - lo) / y_span * plot_h

    points: list[str] = []
    last = values[0]
    for index, ((_, value), unit) in enumerate(zip(items, xs)):
        if index > 0:
            points.append(f"{x_for(unit):.1f},{y_for(last):.1f}")
        points.append(f"{x_for(unit):.1f},{y_for(value):.1f}")
        last = value
    if tail > 0:
        points.append(f"{x_for(span):.1f},{y_for(last):.1f}")

    parts = [f'<svg viewBox="0 0 {W} {H}" class="chart">']
    for tick in ticks(lo, hi):
        y = y_for(tick)
        parts.append(
            f'<line x1="{PAD_L}" x2="{W - PAD_R}" y1="{y:.1f}" y2="{y:.1f}" class="grid"/>'
        )
        parts.append(
            f'<text x="{PAD_L - 8}" y="{y + 4:.1f}" text-anchor="end" class="lbl">{tick:.0f} bb</text>'
        )
    zero = y_for(0)
    parts.append(
        f'<line x1="{PAD_L}" x2="{W - PAD_R}" y1="{zero:.1f}" y2="{zero:.1f}" class="zero"/>'
    )
    if points:
        parts.append(f'<polyline points="{" ".join(points)}" class="line"/>')

    label_every = max(1, len(items) // max(1, plot_w // 70))
    previous_minute: int | None = None
    for index, ((minute, _), unit) in enumerate(zip(items, xs)):
        gap = 10_000 if previous_minute is None else minute - previous_minute
        previous_minute = minute
        if index and gap <= IDLE_COST and index % label_every:
            continue
        parts.append(
            f'<text x="{x_for(unit):.1f}" y="{H - 8}" text-anchor="middle" class="lbl">'
            f"{minute // 60:02d}:{minute % 60:02d}</text>"
        )
    parts.append("</svg>")
    return "".join(parts)
'''
s = s[:start] + new_chart + s[end:]

p.write_text(s, encoding="utf-8", newline="")
print("patched tools/dashboard.py")