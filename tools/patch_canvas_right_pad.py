import sys
from pathlib import Path

path = Path(sys.argv[1])
s = path.read_text(encoding="utf-8")

old = """      value: last,
    });
  }
  return out;
}
"""
new = """      value: last,
    });
  }
  if (out.length > 1) {
    out.push({ label: "", value: last });
  }
  return out;
}
"""
assert s.count(old) == 1, f"anchor {s.count(old)}"
path.write_text(s.replace(old, new), encoding="utf-8", newline="")
print("patched")
