import math
import random
import tempfile
import unittest

from engine.config import load_config
from engine.core.engine import GameEngine
from game.fishing.feature import EXIT_ARROW, EXIT_ZONE

ZONE_LEFT, ZONE_TOP, ZONE_RIGHT, ZONE_BOTTOM = EXIT_ZONE


def is_arrow_pin(x, y):
    return x <= 2 and 33 <= y <= 37


class LakeExitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.e = GameEngine(load_config("game"), save_dir=self.tmp.name)
        self.fishing = self.e.registry.features["fishing"]

    def press(self, x, y):
        self.e.pointer_down(x, y)
        self.e.pointer_up(x, y)

    def test_exit_arrow_is_raised_in_the_bottom_left_corner_clear_of_the_lake(self):
        e = self.e
        e.travel_to("fishing")
        e.render()
        corner = ["".join(str(v) for v in row[0:3]) for row in e.dotpad.matrix[33:38]]
        self.assertEqual(tuple(corner), EXIT_ARROW)
        for y in range(ZONE_TOP, ZONE_BOTTOM + 1):              # the lake outline stays out of the corner
            for x in range(ZONE_LEFT, ZONE_RIGHT + 1):
                if not is_arrow_pin(x, y):
                    self.assertEqual(e.dotpad.matrix[y][x], 0, (x, y))

    def test_exit_corner_is_outside_the_lake(self):
        for y in range(ZONE_TOP, ZONE_BOTTOM + 1):
            for x in range(ZONE_LEFT, ZONE_RIGHT + 1):
                self.assertFalse(self.fishing.inside_lake(x, y), (x, y))

    def test_lake_still_spans_the_pad(self):
        g = self.fishing.lake_geometry()
        self.assertEqual(round(g["x"] - g["rx"]), 2)                 # symmetric: two pins in from each side
        self.assertEqual(g["x"], (self.e.dotpad.width - 1) / 2)
        self.assertEqual(round(g["x"] + g["rx"]), self.e.dotpad.width - 3)
        self.assertEqual(round(g["y"] - g["ry"]), 2)
        self.assertEqual(round(g["y"] + g["ry"]), self.e.dotpad.height - 3)

    def test_exit_arrow_says_village_and_leads_there_without_casting(self):
        e = self.e
        e.resources["fishing_rod"] = 1
        for x, y in ((1, 35), (0, 33), (5, 39)):
            e.travel_to("fishing")
            e.render()
            obj = e.find_object(x, y)
            self.assertIsNotNone(obj, (x, y))
            self.assertEqual(e.get_object_tts(obj), "Village")
            self.assertEqual(e.get_hover_sfx(obj), "hover_navigation")
            attempts = e.fishing_attempts
            self.press(x, y)
            self.assertEqual(e.current_location, "town")
            self.assertEqual(e.fishing_attempts, attempts)

    def test_exit_works_without_a_rod(self):
        e = self.e
        e.resources["fishing_rod"] = 0
        e.travel_to("fishing")
        self.press(1, 35)
        self.assertEqual(e.current_location, "town")

    def test_keyboard_exit_still_leads_to_the_village(self):
        e = self.e
        e.travel_to("fishing")
        e.navigate_key("left")
        self.assertEqual(e.current_location, "town")

    def test_press_inside_the_lake_still_casts(self):
        e = self.e
        e.resources["fishing_rod"] = 1
        e.travel_to("fishing")
        x, y = e.fishing_target
        self.press(x, y)
        self.assertEqual(e.current_location, "fishing")
        self.assertEqual(e.fishing_attempts, 1)

    def test_fishing_targets_stay_inside_the_lake_and_away_from_the_exit(self):
        e = self.e
        for seed in range(500):
            random.seed(seed)
            self.fishing.new_target()
            x, y = e.fishing_target
            with self.subTest(seed=seed):
                self.assertTrue(self.fishing.inside_lake(x, y))
                # The nearest pin of the exit corner is farther than the "near" radius.
                dx = max(ZONE_LEFT - x, 0, x - ZONE_RIGHT)
                dy = max(ZONE_TOP - y, 0, y - ZONE_BOTTOM)
                self.assertGreater(math.hypot(dx, dy), e.config["fishing"]["near_radius"])


if __name__ == "__main__":
    unittest.main()
