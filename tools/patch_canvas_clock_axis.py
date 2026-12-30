import sys
from pathlib import Path

path = Path(sys.argv[1])
s = path.read_text(encoding="utf-8")

if "buildClockSeries" in s:
    print("already patched")
    raise SystemExit(0)

helper_anchor = "export default function StrategyProfitability() {\n"
assert s.count(helper_anchor) == 1, f"component anchor {s.count(helper_anchor)}"
helper = '''function clockToMinutes(value: string | null | undefined): number | null {
  if (!value || typeof value !== "string") return null;
  const m = value.match(/^(\\d{1,2}):(\\d{2})$/);
  if (!m) return null;
  return Number(m[1]) * 60 + Number(m[2]);
}

type ClockPoint = { label: string; value: number };

function buildClockSeries(
  values: number[],
  times: (string | null)[] | undefined,
  startClock: string | null | undefined,
  endClock: string | null | undefined,
): ClockPoint[] | null {
  const start = clockToMinutes(startClock);
  const end = clockToMinutes(endClock);
  if (start === null || end === null || values.length === 0) return null;
  const byMinute = new Map<number, number>();
  (times ?? []).forEach((t, i) => {
    const minute = clockToMinutes(t);
    if (minute !== null) byMinute.set(minute, values[i]);
  });
  const out: ClockPoint[] = [];
  let last = values[0] ?? 0;
  for (let minute = start; minute <= end; minute += 1) {
    const hit = byMinute.get(minute);
    if (hit !== undefined) last = hit;
    const label =
      minute % 60 === 0
        ? `${String(Math.floor(minute / 60)).padStart(2, "0")}:00`
        : "";
    out.push({ label, value: last });
  }
  return out;
}

'''
s = s.replace(helper_anchor, helper + helper_anchor)

calc_anchor = """  const cumValues = [...(dayRow?.cumulative_bb ?? [])];
  const cumAxis = cumChartYAxis(cumValues);
"""
assert s.count(calc_anchor) == 1, f"calc anchor {s.count(calc_anchor)}"
s = s.replace(
    calc_anchor,
    calc_anchor
    + """  const cumClock = buildClockSeries(
    cumValues,
    dayRow?.times,
    dayRow?.time_start,
    dayRow?.time_end,
  );
  const cumSeries = cumClock ? cumClock.map((p) => p.value) : cumValues;
""",
)

chart_old = """          <LineChart
            categories={cumValues.map((_, i) => String(i + 1))}
"""
assert s.count(chart_old) == 1, f"chart anchor {s.count(chart_old)}"
s = s.replace(
    chart_old,
    """          <LineChart
            categories={
              cumClock
                ? cumClock.map((p) => p.label)
                : cumValues.map((_, i) => String(i + 1))
            }
""",
)

data_old = """                name: "Cumulative net (bb)",
                data: cumValues,
"""
assert s.count(data_old) == 1, f"data anchor {s.count(data_old)}"
s = s.replace(data_old, data_old.replace("data: cumValues", "data: cumSeries"))

axis_old = "X: Hand index that day"
print("axis hits:", s.count(axis_old))
s = s.replace(axis_old, "X: Time of day, from the first hand to now")

foot_old = "per-hand cumulative profit in big blinds, starting at 0 that day."
print("foot hits:", s.count(foot_old))
s = s.replace(foot_old, "cumulative profit in big blinds over the session, starting at 0 that day.")

path.write_text(s, encoding="utf-8", newline="")
print("patched")
