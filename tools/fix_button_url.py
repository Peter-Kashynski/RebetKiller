"""Point the browser button at the absolute file URL and make it launch a tab."""
from __future__ import annotations

import py_compile
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DASH = ROOT / "tools" / "dashboard.py"
OUT = ROOT / "runs" / "dashboard.html"

NEW_FN = '''def add_browser_button(path: Path | None = None) -> None:
    """Aim the dashboard's browser button at this file and make it open a tab."""
    target = path or Path(__file__).resolve().parents[1] / "runs" / "dashboard.html"
    if not target.is_file():
        return
    html = target.read_text(encoding="utf-8")
    url = target.resolve().as_uri()

    if 'id="open-browser"' in html:
        html = html.replace('href="dashboard.html"', f'href="{url}"')
        html = html.replace('href="#"', f'href="{url}"')
    else:
        block = (
            '\\n<a id="open-browser" href="' + url + '" target="_blank" rel="noopener"\\n'
            '   style="display:inline-block;margin:10px 0 4px;padding:9px 18px;'
            'border-radius:8px;background:#2f6feb;color:#fff;border:1px solid #6ea0ff;'
            'font:800 13px/1.2 ui-sans-serif,system-ui,sans-serif;text-decoration:none">'
            '&#8599; Open in browser</a>'
        )
        anchor = "<h1>RebetKiller P&L</h1>"
        if anchor in html:
            html = html.replace(anchor, anchor + block, 1)
        else:
            body = html.find("<body")
            if body == -1:
                return
            end = html.find(">", body) + 1
            html = html[:end] + block + html[end:]

    if 'id="open-browser-toast"' not in html:
        script = """
<div id="open-browser-toast" style="position:fixed;top:16px;left:50%;
   transform:translateX(-50%);z-index:9999;padding:9px 14px;border-radius:8px;
   background:#24303f;color:#e8eef7;font:600 12px/1.3 ui-sans-serif,system-ui,sans-serif;
   display:none"></div>
<script>
(function () {
  var btn = document.getElementById("open-browser");
  var toast = document.getElementById("open-browser-toast");
  if (!btn) return;
  var url = btn.href;
  function say(msg) {
    toast.textContent = msg;
    toast.style.display = "block";
    setTimeout(function () { toast.style.display = "none"; }, 5000);
  }
  btn.addEventListener("click", function (ev) {
    if (window.location.protocol === "file:") return;
    ev.preventDefault();
    var win = window.open(url, "_blank");
    if (win) return;
    if (navigator.clipboard) {
      navigator.clipboard.writeText(url).then(function () {
        say("Viewer blocked it - path copied, paste it into your browser");
      });
    } else {
      say("Viewer blocked it - open " + url);
    }
  });
})();
</script>
"""
        if "</body>" in html:
            html = html.replace("</body>", script + "\\n</body>", 1)
        else:
            html += script
    target.write_text(html, encoding="utf-8")
'''

ENTRY = '''

if __name__ == "__main__":
    _exit_code = 0
    try:
        main()
    except SystemExit as _exc:
        _exit_code = _exc.code if isinstance(_exc.code, int) else 0
    finally:
        add_browser_button()
    raise SystemExit(_exit_code)
'''


def main() -> None:
    text = DASH.read_text(encoding="utf-8")
    match = re.search(r"\ndef add_browser_button\(.*?(?=\ndef |\nif __name__|\Z)", text, re.S)
    if not match:
        raise SystemExit("add_browser_button not found")
    text = text[: match.start()] + "\n" + NEW_FN + text[match.end():]

    if 'if __name__ == "__main__":' not in text:
        text = text.rstrip("\n") + ENTRY
        print("  ok  entry hook restored")
    else:
        print("  ok  entry hook present")

    tmp = DASH.parent / "dashboard.urltmp.py"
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
    print(f"absolute file url in href: {'file:///' in html}")
    print(f"click handler present: {'open-browser-toast' in html}")
    idx = html.find('id="open-browser"')
    if idx >= 0:
        print("\n--- rendered anchor ---")
        print(html[idx: idx + 260])
    print(f"\nopen: {OUT.resolve().as_uri()}")


if __name__ == "__main__":
    main()
