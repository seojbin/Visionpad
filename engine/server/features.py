"""What each feature contributes to the browser page, read from the feature registry.

game.html is served with placeholders filled in at request time:
    <!-- feature-sounds -->   ->  window.DOTDEW_FEATURE_SOUNDS = {name: url}, from reg.sound();
                                  placed before game-audio.js, which reads it.
    <!-- feature-scripts -->  ->  a <script> tag for every game/<name>/client.js, between pages.js and
                                  game.js, ordered by engine/core/order.py ClientScripts, then
                                  game.ENABLED. "?v=" is a hash of the file, so browsers refetch a
                                  changed script and keep a cached one otherwise.

    python -m engine.server.features --sounds   prints the sound map as JSON (used by the Node tests).
"""
import hashlib
import json

import game
from engine.core.order import ClientScripts
from engine.paths import GAME_DIR, WEB_DIR

SOUNDS_PLACEHOLDER = "<!-- feature-sounds -->"
SCRIPTS_PLACEHOLDER = "<!-- feature-scripts -->"


def sound_urls(registry):
    """{sound name: URL} for every sound a feature registered with reg.sound()."""
    return dict(registry.sounds)


def client_scripts():
    """URLs of the enabled features' client.js files, in load order."""
    found = [(name, GAME_DIR / name / "client.js") for name in game.ENABLED]
    found = [(name, path) for name, path in found if path.is_file()]
    unlisted = len(found) * 1000  # unlisted scripts after every ClientScripts entry, in ENABLED order
    ordered = sorted(enumerate(found), key=lambda entry: (getattr(ClientScripts, entry[1][0].upper(), unlisted), entry[0]))
    return [f"/static/features/{name}/client.js?v={hashlib.sha1(path.read_bytes()).hexdigest()[:10]}"
            for _, (name, path) in ordered]


def inline_json(value):
    """JSON that is safe inside an inline <script> element."""
    return json.dumps(value, separators=(",", ":")).replace("</", "<\\/")


def game_html(registry):
    """engine/web/game.html with the feature placeholders filled in."""
    page = (WEB_DIR / "game.html").read_text(encoding="utf-8")
    for placeholder in (SOUNDS_PLACEHOLDER, SCRIPTS_PLACEHOLDER):
        if page.count(placeholder) != 1:
            raise ValueError(f"game.html needs exactly one {placeholder}")
    sounds = f"<script>window.DOTDEW_FEATURE_SOUNDS={inline_json(sound_urls(registry))};</script>"
    scripts = "".join(f'<script src="{url}"></script>' for url in client_scripts())
    return page.replace(SOUNDS_PLACEHOLDER, sounds).replace(SCRIPTS_PLACEHOLDER, scripts)


def main(argv=None):
    import argparse
    import tempfile

    from engine.config import load_config
    from engine.core.engine import GameEngine

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sounds", action="store_true", help="print the feature sound map as JSON")
    args = parser.parse_args(argv)
    with tempfile.TemporaryDirectory() as tmp:
        registry = GameEngine(load_config("game"), save_dir=tmp).registry
    if args.sounds:
        print(json.dumps(sound_urls(registry)))


if __name__ == "__main__":
    main()
