"""Fix the dirty-out expectation: 9h is dirty, 2h is not."""

from __future__ import annotations

from pathlib import Path

path = Path("tests/test_nut_flush.py")
src = path.read_text(encoding="utf-8")

OLD = '''    dirty = dirty_outs(["5h", "6h", "7h"], "h")
    assert "4h" in dirty and "8h" in dirty
    assert "9h" not in dirty
'''
NEW = '''    dirty = dirty_outs(["5h", "6h", "7h"], "h")
    assert dirty == {"3h", "4h", "8h", "9h"}
    assert "2h" not in dirty
'''

if OLD not in src:
    raise SystemExit("test body not found")

path.write_text(src.replace(OLD, NEW, 1), encoding="utf-8")
print("test updated")
