"""reg.sound: a feature declares the browser sounds stored in its own folder (engine/core/registry.py)."""
import unittest

import game.fishing.feature  # noqa: F401  (the test features below live in its module, so in game/fishing/)
from engine.core.registry import Feature, Registry


def feature(name, *sounds, **kw):
    """A feature class registered as if it were game/fishing/feature.py."""
    def register(self, reg):
        for args in sounds:
            reg.sound(*args, **kw)
    return type(name.title(), (Feature,), {"name": name, "register": register,
                                            "__module__": "game.fishing.feature"})


class SoundTests(unittest.TestCase):
    def build(self, *features):
        return Registry.build(object(), list(features))

    def test_registers_a_url_under_static_features(self):
        registry = self.build(feature("one", ("splash", "audio/splash.mp3")))
        self.assertEqual(registry.sounds, {"splash": "/static/features/fishing/audio/splash.mp3"})
        self.assertEqual(registry.sound_owners, {"splash": "one"})

    def test_version_is_added_as_a_query(self):
        registry = self.build(feature("one", ("splash", "audio/splash.mp3"), version="2"))
        self.assertEqual(registry.sounds["splash"], "/static/features/fishing/audio/splash.mp3?v=2")

    def test_a_file_in_another_feature_folder(self):
        """Cooking plays crack.mp3, which is kept in game/cook/audio/."""
        registry = self.build(feature("one", ("crack", "../cook/audio/crack.mp3")))
        self.assertEqual(registry.sounds["crack"], "/static/features/cook/audio/crack.mp3")

    def test_duplicate_names_raise(self):
        with self.assertRaisesRegex(ValueError, "already registered"):
            self.build(feature("one", ("splash", "audio/splash.mp3")),
                       feature("two", ("splash", "audio/splash.mp3")))

    def test_unknown_file_fails(self):
        with self.assertRaises(FileNotFoundError):
            self.build(feature("one", ("splash", "audio/nothing.mp3")))

    def test_only_audio_folders_inside_game(self):
        with self.assertRaisesRegex(ValueError, "audio/"):
            self.build(feature("one", ("code", "feature.py")))
        with self.assertRaisesRegex(ValueError, "outside game/"):
            self.build(feature("one", ("readme", "../../README.md")))


if __name__ == "__main__":
    unittest.main()
