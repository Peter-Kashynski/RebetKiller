import sys
from pathlib import Path

lines = Path(sys.argv[1]).read_text(encoding="utf-8").splitlines()
start = max(0, len(lines) - 400)
print(f"--- last {len(lines) - start} of {len(lines)} lines ---")
for i in range(start, len(lines)):
    print(f"{i + 1:>5} {lines[i]}")
