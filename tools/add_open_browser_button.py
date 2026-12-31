"""Add an "Open in browser" button to the generated dashboard."""
from __future__ import annotations

import py_compile
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DASH = ROOT / "tools" / "dashboard.py"
OUT = ROOT / "runs" / "dashboard.html"

CHANGES: list[str] = []

BUTTON = """
<a id="open-browser" href="{url}" target="_blank" rel="noopener"
   style="position:fixed;top:10px;right:14px;z-index:9990;display:inline-flex;
   align-items:center;gap:6px;padding:7px 12px;border-radius:999px;
   background:#1b2230;color:#e8eef7;border:1px solid #2f3a4d;
   font:600 12px/1.2 ui-sans-serif,system-ui,sans-serif;text-decoration:none;
   box-shadow:0 6px 18px rgba(0,0,0,.35)">&#8599; Open in browser</a>
<div id="open-browser-toast" style="position:fixed;top:52px;right:14px;z-index:9990;
   padding:8px 12px;border-radius:8px;background:#24303f;color:#e8eef7;
   font:500 12px/1.3 ui-sans-serif,system-ui,sans-serif;display:none"></div>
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
"""

HELPER = '''

def add_browser_button(path: Path | None = None) -> None:
    """Inject the "Open in browser" control into a freshly written dashboard."""
    target = path or Path(__file__).resolve().parents[1] / "runs" / "dashboard.html"
    if not target.is_file():
        return
    html = target.read_text(encoding="utf-8")
    if 'id="open-browser"' in html:
        return
    block = BUTTON.replace("{url}", target.resolve().as_uri())
    for marker in ("</body>", "</html>"):
        if marker in html:
            html = html.replace(marker, block + "\\n" + marker, 1)
            break
    else:
        html = html + block
    target.write_text(html, encoding="utf-8")
'''


def main() -> None:
    text = DASH.read_text(encoding="utf-8")
    if "def add_browser_button(" in text:
        print("  ok  helper already present")
    else:
        entry = re.search(r'^if __name__ == "__main__":\n((?:[ \t]+[^\n]*\n)+)', text, re.M)
        if entry:
            body = entry.group(1)
            text = (
                text[: entry.start()]
                + HELPER
                + "\n\nif __name__ == \"__main__\":\n"
                + body
                + "    add_browser_button()\n"
                + text[entry.end():]
            )
        else:
            text = text.rstrip("\n") + "\n" + HELPER + (
                '\n\nif __name__ == "__main__":\n    main()\n    add_browser_button()\n'
            )
        CHANGES.append("dashboard: button helper and entry hook added")

    tmp = DASH.parent / "dashboard.btntmp.py"
    tmp.write_text(text, encoding="utf-8")
    try:
        py_compile.compile(str(tmp), doraise=True)
    except py_compile.PyCompileError as exc:
        tmp.unlink()
        raise SystemExit(f"compile failed:\n{exc}")
    tmp.unlink()
    DASH.write_text(text, encoding="utf-8")

    print("\n".join(f"  ok  {c}" for c in CHANGES) or "  (no changes)")

    proc = subprocess.run([sys.executable, str(DASH)], cwd=ROOT)
    print(f"\ndashboard exit {proc.returncode}")
    if OUT.is_file():
        html = OUT.read_text(encoding="utf-8")
        print(f"  button present: {'id=\"open-browser\"' in html}")
        print(f"  file url: {OUT.resolve().as_uri()}")
    else:
        print(f"  missing output: {OUT}")


if __name__ == "__main__":
    main()
