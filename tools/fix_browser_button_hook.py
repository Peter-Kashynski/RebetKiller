"""Make the button injection survive main()'s SystemExit."""
from __future__ import annotations

import py_compile
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DASH = ROOT / "tools" / "dashboard.py"
OUT = ROOT / "runs" / "dashboard.html"


def main() -> None:
    text = DASH.read_text(encoding="utf-8")
    entry = re.search(r'^if __name__ == "__main__":\n((?:[ \t]+[^\n]*\n)+)', text, re.M)
    if not entry:
        raise SystemExit("no __main__ block found")

    body = re.sub(r"^[ \t]*add_browser_button\(\)\n", "", entry.group(1), flags=re.M)
    body = "".join(
        ("    " + line) if line.strip() else line
        for line in body.splitlines(keepends=True)
    )
    if not body.endswith("\n"):
        body += "\n"

    rebuilt = (
        'if __name__ == "__main__":\n'
        "    _exit_code = 0\n"
        "    try:\n"
        + body
        + "    except SystemExit as _exc:\n"
        "        _exit_code = _exc.code if isinstance(_exc.code, int) else 0\n"
        "    finally:\n"
        "        add_browser_button()\n"
        "    raise SystemExit(_exit_code)\n"
    )
    text = text[: entry.start()] + rebuilt + text[entry.end():]

    tmp = DASH.parent / "dashboard.entrytmp.py"
    tmp.write_text(text, encoding="utf-8")
    try:
        py_compile.compile(str(tmp), doraise=True)
    except py_compile.PyCompileError as exc:
        tmp.unlink()
        raise SystemExit(f"compile failed:\n{exc}")
    tmp.unlink()
    DASH.write_text(text, encoding="utf-8")

    print("entry block is now:")
    for line in rebuilt.rstrip("\n").splitlines():
        print("  " + line)

    proc = subprocess.run([sys.executable, str(DASH)], cwd=ROOT)
    print(f"\ndashboard exit {proc.returncode}")

    html = OUT.read_text(encoding="utf-8") if OUT.is_file() else ""
    idx = html.find('id="open-browser"')
    print(f"button in output: {idx >= 0}")
    if idx >= 0:
        print(f"offset {idx} of {len(html)}")
    print(f"open: {OUT.resolve().as_uri()}")


if __name__ == "__main__":
    main()
