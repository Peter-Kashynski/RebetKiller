from pathlib import Path

p = Path("tools/live_probe.py")
s = p.read_text(encoding="utf-8")
old = "from src.dom.cdp import list_targets\n"
new = (
    "from pathlib import Path\n\n"
    "sys.path.insert(0, str(Path(__file__).resolve().parents[1]))\n\n"
    "from src.dom.cdp import list_targets\n"
)
assert s.count(old) == 1, f"anchor {s.count(old)}"
p.write_text(s.replace(old, new), encoding="utf-8", newline="")
print("patched")
