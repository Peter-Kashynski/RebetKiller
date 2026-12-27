from pathlib import Path

p = Path("src/decision/team_preflop.py")
s = p.read_text(encoding="utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
old = (
    '            require_partner_name=bool(data.get("require_partner_name", True))'
    + nl
    + '            allow_any_offset=bool(data.get("allow_any_offset", True)),'
)
new = (
    '            require_partner_name=bool(data.get("require_partner_name", True)),'
    + nl
    + '            allow_any_offset=bool(data.get("allow_any_offset", True)),'
)
if s.count(old) != 1:
    raise SystemExit(f"anchor {s.count(old)}x")
p.write_text(s.replace(old, new, 1), encoding="utf-8")
print("ok")