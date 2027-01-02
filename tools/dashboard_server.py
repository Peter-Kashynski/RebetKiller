import contextlib
import http.server
import importlib.util
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "runs" / "dashboard.html"
REFRESH_S = 30

spec = importlib.util.spec_from_file_location("dashboard", ROOT / "tools" / "dashboard.py")
dashboard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dashboard)

AUTO = (
    "<script>"
    "(function(){try{var d=localStorage.getItem('rk-day');"
    "var p=document.getElementById('day-pick');"
    "if(d&&p&&d>=p.min&&d<=p.max){p.value=d;p.dispatchEvent(new Event('change'));}}catch(e){}})();"
    "setInterval(function(){"
    "var p=document.getElementById('day-pick');"
    "if(p&&p.value){try{localStorage.setItem('rk-day',p.value);}catch(e){}}"
    "location.reload();"
    "}," + str(REFRESH_S * 1000) + ");"
    "</script>"
)


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                dashboard.main()
        except Exception as exc:
            print("rebuild failed:", exc)
        try:
            html = PAGE.read_text(encoding="utf-8")
        except OSError:
            html = "<h1>dashboard.html missing</h1>"
        html = html.replace("</body>", AUTO + "</body>", 1) if "</body>" in html else html + AUTO
        body = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def main() -> int:
    port = 18766
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler) as srv:
        print(f"dashboard: http://127.0.0.1:{port}/  (rebuilds per load, auto-refresh {REFRESH_S}s)")
        srv.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
