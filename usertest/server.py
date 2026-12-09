"""Tiny local server for the tactile comparison test (standard library only).

    python tactile-compare/server.py [--port 8013] [--no-browser]

Serves this folder and, unchanged, the game's Dot Pad modules:
    /pad/hardware.mjs, /pad/bluetooth-pad.mjs   <- engine/web/core/pad/
    /pad/vendor/DotPadSDK-3.0.3.js              <- engine/web/core/pad/vendor/, else web/vendor/
For the playable minigames of user test 2 it also runs the game engine in this process
(usertest2/minigames.py) and serves the game's sound player and sounds:
    POST /api/mg/start {key}, /api/mg/pointer {kind, x, y}, /api/mg/tick, /api/mg/stop
    GET  /api/feature-sounds.js, /static/...   <- engine/web/ and game/<feature>/audio|assets/
The game server is not needed. Web Serial and Web Bluetooth work only on localhost in Chrome or Edge.
"""
import argparse
import functools
import http.server
import json
import sys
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
WEB = REPO / "engine" / "web"
GAME = REPO / "game"
sys.path.insert(0, str(HERE / "usertest2"))
sys.path.insert(0, str(REPO))
import minigames  # noqa: E402  (usertest2/minigames.py; imports the engine only when a minigame starts)

SESSION = minigames.MinigameSession()


def static_path(parts):
    """/static/<path> as the game server maps it (engine/server/routes/static.py): a feature's audio/ and
    assets/ come from game/<name>/, everything else from engine/web/ (old locations as a fallback)."""
    if len(parts) >= 4 and parts[0] == "features" and parts[2] in ("audio", "assets"):
        return GAME.joinpath(parts[1], *parts[2:])
    target = WEB.joinpath(*parts)
    if not target.exists():
        try:
            from engine.server.routes.static import legacy_path
            moved = legacy_path("/".join(parts))
            if moved:
                target = WEB.joinpath(*moved.split("/"))
        except ImportError:
            pass
    return target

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
        if parts[:1] == ["static"]:
            return str(static_path(parts[1:]))
        return str(HERE.joinpath(*parts)) if parts else str(HERE)

    def send_json(self, status, payload, content_type="application/json"):
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if urllib.parse.urlsplit(self.path).path == "/api/feature-sounds.js":
            try:
                return self.send_json(200, minigames.feature_sounds_script().encode("utf-8"), "text/javascript")
            except Exception as error:   # the page still works without sounds
                return self.send_json(200, f"console.warn({json.dumps(str(error))});".encode("utf-8"), "text/javascript")
        return super().do_GET()

    def do_POST(self):
        path = urllib.parse.urlsplit(self.path).path
        try:
            length = int(self.headers.get("Content-Length") or 0)
            data = json.loads(self.rfile.read(length) or b"{}") if length else {}
            if path == "/api/mg/start":
                return self.send_json(200, SESSION.start(str(data.get("key"))))
            if path == "/api/mg/pointer":
                if data.get("kind") not in ("move", "down", "drag", "up"):
                    return self.send_json(400, {"error": "kind must be move, down, drag or up"})
                x, y = float(data["x"]), float(data["y"])
                if not (0 <= x < 60 and 0 <= y < 40):
                    return self.send_json(400, {"error": "pointer outside the pad"})
                return self.send_json(200, SESSION.pointer(data["kind"], x, y))
            if path == "/api/mg/tick":
                return self.send_json(200, SESSION.tick())
            if path == "/api/mg/stop":
                return self.send_json(200, SESSION.stop())
            return self.send_json(404, {"error": "unknown endpoint"})
        except (KeyError, LookupError, ValueError) as error:
            return self.send_json(409, {"error": str(error)})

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
