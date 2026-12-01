"""What each feature contributes to the browser page, read from the feature registry.

game.html is served with placeholders filled in at request time:
    <!-- feature-sounds -->   ->  window.DOTDEW_FEATURE_SOUNDS = {name: url}, from reg.sound();
                                  placed before game-audio.js, which reads it.

    python -m engine.server.features --sounds   prints the sound map as JSON (used by the Node tests).
"""
import json

from engine.paths import WEB_DIR

SOUNDS_PLACEHOLDER = "<!-- feature-sounds -->"


def sound_urls(registry):
    """{sound name: URL} for every sound a feature registered with reg.sound()."""
    return dict(registry.sounds)


def inline_json(value):
    """JSON that is safe inside an inline <script> element."""
    return json.dumps(value, separators=(",", ":")).replace("</", "<\\/")


def game_html(registry):
    """engine/web/game.html with the feature placeholders filled in."""
    page = (WEB_DIR / "game.html").read_text(encoding="utf-8")
    if page.count(SOUNDS_PLACEHOLDER) != 1:
        raise ValueError(f"game.html needs exactly one {SOUNDS_PLACEHOLDER}")
    sounds = f"<script>window.DOTDEW_FEATURE_SOUNDS={inline_json(sound_urls(registry))};</script>"
    return page.replace(SOUNDS_PLACEHOLDER, sounds)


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
