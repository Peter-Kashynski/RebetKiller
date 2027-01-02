import json, datetime
from pathlib import Path

print("local date", datetime.date.today().isoformat())
print("utc date  ", datetime.datetime.now(datetime.timezone.utc).date().isoformat())

for p in sorted(Path("runs").glob("*.json")):
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        print(p.name, "unreadable:", exc)
        continue
    if not isinstance(data, dict):
        continue
    days = [k for k in data if isinstance(k, str) and len(k) == 10 and k[4] == "-"]
    stamp = datetime.datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")
    print(f"{p.name}: mtime {stamp} · {len(data)} keys · day-keys {days[-6:]}")

last = None
for lp in sorted(Path("runs").glob("*.jsonl")):
    for line in lp.read_text(encoding="utf-8", errors="replace").splitlines():
        if '"hand_pnl"' in line:
            try:
                ts = json.loads(line).get("ts")
            except Exception:
                continue
            if ts and (last is None or ts > last[0]):
                last = (ts, lp.name)
print("newest hand_pnl row:", last)
