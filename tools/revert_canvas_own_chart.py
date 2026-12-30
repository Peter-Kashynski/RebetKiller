import sys
from pathlib import Path

path = Path(sys.argv[1])
s = path.read_text(encoding="utf-8")

if "function ClockChart" not in s:
    print("nothing to revert")
    raise SystemExit(0)

start = s.index("function ClockChart({")
end = s.index("export default function StrategyProfitability() {")
s = s[:start] + s[end:]

new_chart = """          <ClockChart
            points={
              cumClock ??
              cumSeries.map((v, i) => ({ label: String(i + 1), value: v }))
            }
            yMin={cumAxis.yMin}
            yMax={cumAxis.yMax}
          />
"""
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
assert s.count(new_chart) == 1, f"chart anchor {s.count(new_chart)}"
s = s.replace(new_chart, old_chart)

path.write_text(s, encoding="utf-8", newline="")
print("reverted")
