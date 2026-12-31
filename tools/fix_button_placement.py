"""Put the browser button beside Reload, in a colour you cannot miss."""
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
    """Inject an "Open in browser" button next to Reload in the dashboard."""
    target = path or Path(__file__).resolve().parents[1] / "runs" / "dashboard.html"
    if not target.is_file():
        return
    html = target.read_text(encoding="utf-8")
    if 'id="open-browser"' in html:
        return
    block = """
<a id="open-browser" href="{url}" target="_blank" rel="noopener"
   style="display:inline-flex;align-items:center;gap:6px;margin-left:8px;
   padding:6px 14px;border-radius:8px;background:#2f6feb;color:#ffffff;
   border:1px solid #4f8bff;font:700 13px/1.2 ui-sans-serif,system-ui,sans-serif;
   text-decoration:none;box-shadow:0 2px 10px rgba(47,111,235,.45)">&#8599; Open in browser</a>
<div id="open-browser-toast" style="position:fixed;top:14px;left:50%;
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

    inserted = False
    pos = html.find(">Reload<")
    if pos != -1:
        closes = [i for i in (html.find("</button>", pos), html.find("</a>", pos)) if i != -1]
        if closes:
            close = min(closes)
            end = close + (
                len("</button>") if html.startswith("</button>", close) else len("</a>")
            )
            html = html[:end] + block + html[end:]
            inserted = True
    if not inserted:
        body = html.find("<body")
        end = html.find(">", body) + 1 if body != -1 else 0
        html = html[:end] + block + html[end:]
    target.write_text(html, encoding="utf-8")
'''


def main() -> None:
    text = DASH.read_text(encoding="utf-8")
    match = re.search(r"\ndef add_browser_button\(.*?(?=\ndef |\Z)", text, re.S)
    if not match:
        raise SystemExit("add_browser_button not found")
    text = text[: match.start()] + "\n" + NEW_FN + text[match.end():]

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
    print(f"button in output: {idx >= 0}")
    if idx >= 0:
        rel = html.find(">Reload<")
        print(f"placed after Reload: {rel != -1 and 0 < idx - rel < 400}")
    print(f"open: {OUT.resolve().as_uri()}")


if __name__ == "__main__":
    main()
