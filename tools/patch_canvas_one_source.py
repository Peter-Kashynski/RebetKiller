import sys
from pathlib import Path

path = Path(sys.argv[1])
s = path.read_text(encoding="utf-8")

old = """      const sidecar = isPnlDashboard(sidecarPnl) ? sidecarPnl : null;
      const live = liveDashboardSnapshot();
      const embedded = embeddedDashboardSnapshot();
      const fresh = newestDashboardSnapshot(sidecar) ?? pickNewestDashboard(live, embedded);
"""
new = """      const sidecar = isPnlDashboard(sidecarPnl) ? sidecarPnl : null;
      const fresh = newestDashboardSnapshot(sidecar);
"""
assert s.count(old) == 1, f"anchor {s.count(old)}"
path.write_text(s.replace(old, new), encoding="utf-8", newline="")
print("patched")
