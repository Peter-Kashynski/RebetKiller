from pathlib import Path

p = Path("src/actuation/table_caps.py")
s = p.read_text(encoding="utf-8")
old = '''    if not url:
        return None
    match = _TABLE_ID.search(url)
'''
new = '''    if not url or not isinstance(url, str):
        return None
    match = _TABLE_ID.search(url)
'''
assert s.count(old) == 1, f"anchor {s.count(old)}"
p.write_text(s.replace(old, new), encoding="utf-8", newline="")
print("patched")
