"""Put the browser button in the document flow under the title."""
from __future__ import annotations

import py_compile
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DASH = ROOT / "tools" / "dashboard.py"
OUT = ROOT / "runs" / "dashboard.html"

LINK = (
    '\n<a id="open-browser" href="dashboard.html" target="_blank" rel="noopener"\n'
    '   style="display:inline-block;margin:10px 0 4px;padding:9px 18px;border-radius:8px;\n'
    '   background:#2f6feb;color:#fff;border:1px solid #6ea0ff;\n'
    '   font:800 13px/1.2 ui-sans-serif,system-ui,sans-serif;text-decoration:none">\n'
    '   &#8599; Open in browser</a>'
)


def main() -> None:
    text = DASH.read_text(encoding="utf-8")
    if "id=\\\"open-browser\\\"" in text or 'id="open-browser"' in text:
        print("  ok  template already carries the button")
    else:
        anchor = "<h1>RebetKiller P&L</h1>"
        if anchor not in text:
            raise SystemExit("h1 anchor not found in template")
        text = text.replace(anchor, anchor + LINK, 1)
        print("  ok  button added to the template under the title")

    tmp = DASH.parent / "dashboard.h1tmp.py"
    tmp.write_text(text, encoding="utf-8")
    try:
        py_compile.compile(str(tmp), doraise=True)
    except py_compile.PyCompileError as exc:
        tmp.unlink()
        raise SystemExit(f"compile failed:\n{exc}")
    tmp.unlink()
    DASH.write_text(text, encoding="utf-8")

    proc = subprocess.run([sys.executable, str(DASH)], cwd=ROOT)
    print(f"\ndashboard exit {proc.returncode}")

    html = OUT.read_text(encoding="utf-8") if OUT.is_file() else ""
    print(f"button count in output: {html.count('id=\"open-browser\"')}")
    idx = html.find('id="open-browser"')
    if idx >= 0:
        h1 = html.find("<h1>")
        print(f"after the h1: {0 < idx - h1 < 200}")
        print("\n--- rendered region ---")
        print(html[max(0, h1 - 40): idx + 120])
    print(f"\nopen: {OUT.resolve().as_uri()}")


if __name__ == "__main__":
    main()
