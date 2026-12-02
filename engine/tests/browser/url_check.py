"""Every URL the game page and the companion window request must answer 200.

    python engine/tests/browser/url_check.py --record   # write engine/tests/browser/recorded-urls.txt from the web tree
    python engine/tests/browser/url_check.py            # start a server, check recorded + currently referenced URLs

URLs come from a static scan of engine/web/ (HTML, JS, JSON, CSS): quoted asset paths, /static/ and /api/
references, the GameAudio sound list and the texture paths in the companion's asset registry; plus
the feature sounds and client scripts the server puts on the game page (engine/server/features.py).
The Dot Pad SDK (gitignored, downloaded by hand) is reported but not required.
"""
import argparse
import json
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from posixpath import dirname, join, normpath

ROOT = Path(__file__).resolve().parents[3]
WEB = ROOT / "engine" / "web"
GAME = ROOT / "game"
RECORDED = Path(__file__).with_name("recorded-urls.txt")
# The SDK loads liblouis.js only for its text-to-braille translation, which the game never calls.
OPTIONAL = re.compile(r"/vendor/(DotPadSDK-|liblouis)")
QUOTED = re.compile(r"""['"`]([^'"`\s<>]*?\.(?:json|js|mjs|css|png|mp3|html)(?:\?[^'"`\s<>]*)?)['"`]""")
API_GET = ("/api/state", "/api/speech/voices", "/openapi.json")


def served_url(path):
    """URL of a file under engine/web/, or of a feature's browser file in game/ (game.html is also served at '/')."""
    if path.is_relative_to(GAME):
        return "/static/features/" + path.relative_to(GAME).as_posix()
    return "/static/" + path.relative_to(WEB).as_posix()


def web_files():
    """engine/web/ plus each feature's client.js, audio/ and assets/: the files the server publishes."""
    features = [path for folder in sorted(GAME.iterdir()) if folder.is_dir()
                for path in [folder / "client.js", *sorted(folder.glob("audio/*")), *sorted(folder.glob("assets/*"))]]
    return sorted(WEB.rglob("*")) + features


def resolve(base_dir, ref):
    ref = ref.split("#")[0]
    if ref.startswith(("http://", "https://", "data:")) or "${" in ref:
        return None
    if ref.startswith("/"):
        return ref
    path, _, query = ref.partition("?")
    url = normpath(join(base_dir, path))
    return url + ("?" + query if query else "")


def feature_urls():
    """Feature sounds (reg.sound) and client scripts are listed by the server, not written in a file."""
    import tempfile
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from engine.config import load_config
    from engine.core.engine import GameEngine
    from engine.server.features import client_scripts, sound_urls
    with tempfile.TemporaryDirectory() as tmp:
        registry = GameEngine(load_config("game"), save_dir=tmp).registry
    return set(sound_urls(registry).values()) | set(client_scripts())


def scan():
    urls = {"/"} | set(API_GET) | feature_urls()
    for path in web_files():
        if path.suffix not in (".html", ".js", ".mjs", ".json", ".css") or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        base = "/static" if path == WEB / "game.html" else dirname(served_url(path))
        for ref in QUOTED.findall(text):
            url = resolve(base, ref)
            if url and (url.startswith("/static/") or url == "/"):
                urls.add(url)
        # GameAudio builds shared sound URLs from a name list and a template (feature sounds are quoted).
        for names, template in re.findall(r"\[((?:'[\w-]+',?\s*)+)\]\.map\(n => \[n, (?:\w+\[n\] \|\| )?`([^`]+)`\]\)", text):
            for name in re.findall(r"'([\w-]+)'", names):
                urls.add(template.replace("${n}", name))
        if path.name == "visual-assets.json":
            for texture in json.loads(text).get("textures", {}).values():
                urls.add(resolve(dirname(served_url(path)), texture))
    return sorted(urls)


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def fetch(base, url):
    try:
        with urllib.request.urlopen(base + url, timeout=10) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


def check(urls):
    port = free_port()
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "engine.server.main:app", "--host", "127.0.0.1",
                               "--port", str(port), "--log-level", "warning"], cwd=ROOT)
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(150):
            try:
                urllib.request.urlopen(base + "/openapi.json", timeout=1)
                break
            except OSError:
                time.sleep(0.2)
        failures, optional = [], []
        for url in urls:
            status = fetch(base, url)
            if status != 200:
                (optional if OPTIONAL.search(url) else failures).append((url, status))
        return failures, optional
    finally:
        server.terminate()
        server.wait(10)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--record", action="store_true", help="Record the current URL list as the reference")
    args = parser.parse_args()
    current = scan()
    if args.record:
        RECORDED.write_text("\n".join(current) + "\n", encoding="utf-8")
        print(f"Recorded {len(current)} URLs in {RECORDED.relative_to(ROOT)}")
        return 0
    recorded = RECORDED.read_text(encoding="utf-8").split() if RECORDED.exists() else []
    urls = sorted(set(recorded) | set(current))
    failures, optional = check(urls)
    for url, status in optional:
        print(f"optional  {status}  {url}  ({'SDK text translation, never loaded by the game' if 'liblouis' in url else 'Dot Pad SDK not downloaded'})")
    for url, status in failures:
        print(f"FAIL      {status}  {url}")
    print(f"{len(urls)} URLs checked ({len(recorded)} recorded, {len(set(current) - set(recorded))} new): "
          f"{len(failures)} failed, {len(optional)} optional missing")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
