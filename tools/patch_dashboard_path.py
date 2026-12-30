from pathlib import Path

p = Path("tools/dashboard.py")
s = p.read_text(encoding="utf-8")
old = "from pathlib import Path\n\nfrom src.config import ROOT\n"
new = (
    "from pathlib import Path\n\n"
    "sys.path.insert(0, str(Path(__file__).resolve().parents[1]))\n\n"
    "from src.config import ROOT\n"
)
assert s.count(old) == 1, f"anchor {s.count(old)}"
p.write_text(s.replace(old, new), encoding="utf-8", newline="")
print("patched")
