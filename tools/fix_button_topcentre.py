"""Restore the entry hook and place the button where it can be seen."""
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
    """Pin an "Open in browser" button to the top centre of the dashboard."""
    target = path or Path(__file__).resolve().parents[1] / "runs" / "dashboard.html"
    if not target.is_file():
        return
    html = target.read_text(encoding="utf-8")
    if 'id="open-browser"' in html:
        return
    block = """
<a id="open-browser" href="{url}" target="_blank" rel="noopener"
   style="position:fixed;top:12px;left:50%;transform:translateX(-50%);z-index:9990;
   display:inline-flex;align-items:center;gap:7px;padding:9px 18px;border-radius:999px;
   background:#2f6feb;color:#ffffff;border:1px solid #6ea0ff;
   font:800 13px/1.2 ui-sans-serif,system-ui,sans-serif;text-decoration:none;
   box-shadow:0 6px 20px rgba(0,0,0,.55)">&#8599; Open in browser</a>
<div id="open-browser-toast" style="position:fixed;top:56px;left:50%;
   transform:translateX(-50%);z-index:9990;padding:8px 12px;border-radius:8px;
   background:#24303f;color:#e8eef7;font:500 12px/1.3 ui-sans-serif,system-ui,sans-serif;
   display:none"></div>
<script>
(function () {
  var btn = document.getElementById("open-browser");
  var toast = document.getElementById("open-browser-toast");
  var url = btn.href;
  function say(msg) {
    toast.textContent = msg;
    toast.style.display = "block";
    setTimeout(function () { toast.style.display = "none"; }, 4000);
  }
  btn.addEventListener("click", function (ev) {
    if (window.location.protocol === "file:") return;
    ev.preventDefault();
    var win = window.open(url, "_blank");
    if (win) return;
    if (navigator.clipboard) {
      navigator.clipboard.writeText(url).then(function () {
        say("Popup blocked - path copied, paste it into your address bar");
      });
    } else {
      say("Popup blocked - open " + url);
    }
  });
})();
</script>
""".replace("{url}", target.resolve().as_uri())

    body = html.find("<body")
    if body == -1:
        return
    end = html.find(">", body) + 1
    html = html[:end] + block + html[end:]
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
    if "def main(" not in text:
        raise SystemExit("no main() in dashboard.py")

    match = re.search(r"\ndef add_browser_button\(.*?(?=\ndef |\nif __name__|\Z)", text, re.S)
    if match:
        text = text[: match.start()] + "\n" + NEW_FN + text[match.end():]
    else:
        text = text.rstrip("\n") + "\n\n" + NEW_FN

    if 'if __name__ == "__main__":' not in text:
        text = text.rstrip("\n") + ENTRY
        print("  ok  entry hook restored")
    else:
        print("  ok  entry hook already present")

    tmp = DASH.parent / "dashboard.btntmp.py"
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
    idx = html.find('id="open-browser"')
    print(f"button in output: {idx >= 0} at offset {idx} of {len(html)}")
    print(f"open: {OUT.resolve().as_uri()}")


if __name__ == "__main__":
    main()
