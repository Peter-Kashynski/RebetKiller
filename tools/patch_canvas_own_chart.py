import sys
from pathlib import Path

path = Path(sys.argv[1])
s = path.read_text(encoding="utf-8")

if "function ClockChart" in s:
    print("already patched")
    raise SystemExit(0)

anchor = "export default function StrategyProfitability() {\n"
assert s.count(anchor) == 1, f"component anchor {s.count(anchor)}"
chart = '''function ClockChart({
  points,
  yMin,
  yMax,
}: {
  points: ClockPoint[];
  yMin: number;
  yMax: number;
}) {
  const W = 1000;
  const H = 260;
  const padL = 52;
  const padR = 12;
  const padT = 10;
  const padB = 24;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;
  const span = yMax - yMin || 1;
  const yFor = (v: number) => padT + plotH - ((v - yMin) / span) * plotH;
  const xFor = (i: number) =>
    padL + (points.length <= 1 ? plotW / 2 : (i / (points.length - 1)) * plotW);
  const path = points
    .map(
      (p, i) =>
        `${i === 0 ? "M" : "L"}${xFor(i).toFixed(1)},${yFor(p.value).toFixed(1)}`,
    )
    .join(" ");
  const ticks = [0, 1, 2, 3, 4].map((i) => yMin + (span * i) / 4);
  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      preserveAspectRatio="none"
      style={{ width: "100%", height: 260, display: "block" }}
    >
      {ticks.map((t, i) => (
        <g key={i}>
          <line
            x1={padL}
            x2={W - padR}
            y1={yFor(t)}
            y2={yFor(t)}
            stroke="rgba(128,128,128,0.22)"
            strokeWidth={1}
          />
          <text
            x={padL - 8}
            y={yFor(t) + 4}
            textAnchor="end"
            fontSize={12}
            fill="currentColor"
            opacity={0.7}
          >
            {Math.round(t)} bb
          </text>
        </g>
      ))}
      <line
        x1={padL}
        x2={W - padR}
        y1={yFor(0)}
        y2={yFor(0)}
        stroke="rgba(128,128,128,0.65)"
        strokeDasharray="4 4"
      />
      <path d={path} fill="none" stroke="currentColor" strokeWidth={2} />
      {points.map((p, i) =>
        p.label ? (
          <text
            key={`l${i}`}
            x={xFor(i)}
            y={H - 6}
            textAnchor="middle"
            fontSize={12}
            fill="currentColor"
            opacity={0.7}
          >
            {p.label}
          </text>
        ) : null,
      )}
    </svg>
  );
}

'''
s = s.replace(anchor, chart + anchor)

old_chart = """          <LineChart
            categories={
              cumClock
                ? cumClock.map((p) => p.label)
                : cumValues.map((_, i) => String(i + 1))
            }
            series={[
              {
                name: "Cumulative net (bb)",
                data: cumSeries,
                tone: (dayRow?.profit_bb ?? 0) >= 0 ? "success" : "danger",
              },
            ]}
            height={220}
            valueSuffix=" bb"
            beginAtZero={false}
            yMin={cumAxis.yMin}
            yMax={cumAxis.yMax}
            referenceLines={[{ value: 0, label: "0" }]}
            showValues={false}
          />
"""
new_chart = """          <ClockChart
            points={
              cumClock ??
              cumSeries.map((v, i) => ({ label: String(i + 1), value: v }))
            }
            yMin={cumAxis.yMin}
            yMax={cumAxis.yMax}
          />
"""
assert s.count(old_chart) == 1, f"chart anchor {s.count(old_chart)}"
s = s.replace(old_chart, new_chart)

path.write_text(s, encoding="utf-8", newline="")
print("patched")
