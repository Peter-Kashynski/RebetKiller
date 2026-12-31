from pathlib import Path

p = Path("src/stats/strategy_pnl.py")
s = p.read_text(encoding="utf-8")
if '"ts": w.ts,' in s:
    print("ts already plumbed")
    raise SystemExit(0)
field = "    win_screenshot: str | None\n    log_seq: int\n"
assert s.count(field) == 1, f"field anchor {s.count(field)}"
s = s.replace(field, field + "    ts: str | None = None\n")
ctor = "                    log_seq=log_seq,\n"
assert s.count(ctor) == 1, f"ctor anchor {s.count(ctor)}"
s = s.replace(ctor, ctor + '                    ts=rec.get("ts"),\n')
d = '                    "id": str(w.log_seq),\n'
assert s.count(d) == 1, f"dict anchor {s.count(d)}"
s = s.replace(d, d + '                    "ts": w.ts,\n')
p.write_text(s, encoding="utf-8", newline="")
print("plumbed ts")