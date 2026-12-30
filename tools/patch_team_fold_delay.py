from pathlib import Path

p = Path("src/decision/timing.py")
s = p.read_text(encoding="utf-8")
old = """            if kind == ActionKind.FOLD:
                return random.uniform(0.6, 1.4)
"""
new = """            if kind == ActionKind.FOLD:
                # Premium held by the partner: pause so the fold reads deliberate.
                return 2.0
"""
assert s.count(old) == 1, f"anchor {s.count(old)}"
p.write_text(s.replace(old, new), encoding="utf-8", newline="")
print("patched")
