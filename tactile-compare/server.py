"""Tiny local server for the tactile comparison test (standard library only).

    python tactile-compare/server.py [--port 8013] [--no-browser]

Serves this folder and, unchanged, the game's Dot Pad modules:
    /pad/hardware.mjs, /pad/bluetooth-pad.mjs   <- engine/web/core/pad/
    /pad/vendor/DotPadSDK-3.0.3.js              <- engine/web/core/pad/vendor/, else web/vendor/
The game server is not needed. Web Serial and Web Bluetooth work only on localhost in Chrome or Edge.
"""
import argparse
import functools
import http.server
import mimetypes
import posixpath
import threading
import urllib.parse
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
PAD = REPO / "engine" / "web" / "core" / "pad"
VENDOR_FALLBACK = REPO / "web" / "vendor"

mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("text/javascript", ".js")


class Handler(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        path = posixpath.normpath(urllib.parse.unquote(urllib.parse.urlsplit(path).path))
        parts = [p for p in path.split("/") if p and p not in (".", "..")]
        if parts[:1] == ["pad"]:
            rest = parts[1:]
            target = PAD.joinpath(*rest) if rest else PAD
            if rest[:1] == ["vendor"] and not target.exists():
                target = VENDOR_FALLBACK.joinpath(*rest[1:])
            return str(target)
        return str(HERE.joinpath(*parts)) if parts else str(HERE)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8013)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), functools.partial(Handler, directory=str(HERE)))
    url = f"http://localhost:{args.port}/"
    print(f"Tactile comparison test: {url}  (Ctrl+C to stop)")
    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
