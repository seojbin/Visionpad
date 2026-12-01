"""The game page gets each feature's sounds from the registry (reg.sound; engine/server/features.py)."""
import json
import re
import tempfile
import unittest

from engine.config import load_config
from engine.core.engine import GameEngine
from engine.paths import GAME_DIR
from engine.server.features import SOUNDS_PLACEHOLDER, game_html, sound_urls

# The table engine/web/core/game-audio.js hard-coded before features registered their sounds.
OLD_TABLE = {
    'feed': '/static/features/pasture/audio/feed.mp3', 'brush': '/static/features/pasture/audio/brush.mp3?v=2',
    'shear': '/static/features/pasture/audio/cut.mp3',
    'chicken_main': '/static/features/pasture/audio/chicken_main.mp3',
    'chicken_routine': '/static/features/pasture/audio/chicken_routine.mp3',
    'chicken_morning': '/static/features/pasture/audio/chicken_morning.mp3',
    'sheep_main': '/static/features/pasture/audio/sheep_main.mp3',
    'sheep_routine': '/static/features/pasture/audio/sheep_routine.mp3',
    'crack': '/static/features/cook/audio/crack.mp3', 'water': '/static/features/farming/audio/water.mp3',
    'soil': '/static/features/farming/audio/soil.mp3', 'crop': '/static/features/harvest/audio/crop.mp3',
    'cut': '/static/features/cooking/audio/cut.mp3', 'cook': '/static/features/cooking/audio/cook.mp3',
    'pickaxe': '/static/features/mining/audio/pickaxe.mp3', 'break': '/static/features/mining/audio/break.mp3',
    'splash': '/static/features/fishing/audio/splash.mp3',
    **{name: f'/static/features/pets/audio/{name}.mp3' for name in ('dog_main', 'dog_routine', 'cat_main', 'cat_routine')},
    'roulette': '/static/features/roulette/audio/roulette.mp3',
}


class FeatureSoundTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            cls.registry = GameEngine(load_config("game"), save_dir=tmp).registry

    def test_registered_sounds_equal_the_old_table(self):
        self.assertEqual(sound_urls(self.registry), OLD_TABLE)

    def test_every_sound_file_exists(self):
        for name, url in sound_urls(self.registry).items():
            with self.subTest(sound=name):
                path = url.removeprefix("/static/features/").split("?")[0]
                self.assertTrue((GAME_DIR / path).is_file(), path)

    def test_page_defines_the_map_before_game_audio_loads(self):
        page = game_html(self.registry)
        self.assertNotIn(SOUNDS_PLACEHOLDER, page)
        match = re.search(r"<script>window\.DOTDEW_FEATURE_SOUNDS=(.*?);</script>", page)
        self.assertIsNotNone(match)
        self.assertEqual(json.loads(match.group(1)), OLD_TABLE)
        self.assertLess(match.start(), page.index('src="/static/core/game-audio.js'))
        self.assertNotIn("FEATURE_SOUND_URLS = {'", (GAME_DIR.parent / "engine/web/core/game-audio.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
