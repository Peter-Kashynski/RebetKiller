"""Serve runs/dashboard.html on the LAN so a phone on the same Wi-Fi can open it."""

from __future__ import annotations

import argparse
import functools
import http.server
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"


def lan_ip() -> str:
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("8.8.8.8", 80))
        return probe.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        probe.close()


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            self.path = "/dashboard.html"
        super().do_GET()

    def log_message(self, fmt: str, *args) -> None:
        print(f"  {self.address_string()} {fmt % args}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-build", action="store_true")
    args = ap.parse_args()

    if not args.no_build:
        print("rebuilding dashboard ...")
        proc = subprocess.run([sys.executable, str(ROOT / "tools" / "dashboard.py")], cwd=ROOT)
        if proc.returncode:
            print("dashboard build failed")
            return proc.returncode

    if not (RUNS / "dashboard.html").is_file():
        print(f"missing {RUNS / 'dashboard.html'}")
        return 1

    url = f"http://{lan_ip()}:{args.port}/dashboard.html"
    handler = functools.partial(Handler, directory=str(RUNS))
    server = http.server.ThreadingHTTPServer(("0.0.0.0", args.port), handler)

    print()
    print(f"  serving {RUNS}")
    print(f"  on your phone (same Wi-Fi): {url}")
    try:
        import segno

        segno.make(url, error="m").terminal(compact=True)
    except ImportError:
        print("  (pip install segno for a scannable QR here)")
    print("  Ctrl+C to stop")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
