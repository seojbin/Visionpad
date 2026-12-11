import math
import random
import tempfile
import unittest

from engine.config import load_config
from engine.core.engine import GameEngine
from game.fishing.feature import EXIT_ARROW, EXIT_ZONE, ROAD_BOTTOM, ROAD_TOP

ZONE_LEFT, ZONE_TOP, ZONE_RIGHT, ZONE_BOTTOM = EXIT_ZONE


def is_exit_pin(x, y):
    """The up arrow on the top edge (x 16-20, rows 0-2) or the road's lines (x 17 and 19)."""
    if 16 <= x <= 20 and 0 <= y <= 2:
        return EXIT_ARROW[y][x - 16] == '1'
    return x in (17, 19) and ROAD_TOP <= y <= ROAD_BOTTOM


class LakeExitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.e = GameEngine(load_config("game"), save_dir=self.tmp.name)
        self.fishing = self.e.registry.features["fishing"]

    def press(self, x, y):
        self.e.pointer_down(x, y)
        self.e.pointer_up(x, y)

    def test_exit_arrow_and_road_are_raised_on_the_top_edge_clear_of_the_lake(self):
        e = self.e
        e.travel_to("fishing")
        e.render()
        arrow = ["".join(str(v) for v in row[16:21]) for row in e.dotpad.matrix[0:3]]
        self.assertEqual(tuple(arrow), EXIT_ARROW)
        for y in range(ROAD_TOP, ROAD_BOTTOM + 1):              # the road from the village
            self.assertEqual(e.dotpad.matrix[y][16:21], [0, 1, 0, 1, 0], y)
        for y in (ROAD_BOTTOM + 1, ROAD_BOTTOM + 2):              # two lowered rows above the lake outline
            self.assertEqual(e.dotpad.matrix[y][15:22], [0] * 7, y)
        self.assertTrue(any(e.dotpad.matrix[ROAD_BOTTOM + 3][17:20]))   # the outline, three rows below
        for y in range(ZONE_TOP, ZONE_BOTTOM + 1):
            for x in range(ZONE_LEFT, ZONE_RIGHT + 1):
                if not is_exit_pin(x, y):
                    self.assertEqual(e.dotpad.matrix[y][x], 0, (x, y))

    def test_exit_is_outside_the_lake(self):
        for y in range(ZONE_TOP, ZONE_BOTTOM + 1):
            for x in range(ZONE_LEFT, ZONE_RIGHT + 1):
                self.assertFalse(self.fishing.inside_lake(x, y), (x, y))

    def test_lake_sits_below_the_road(self):
        g = self.fishing.lake_geometry()
        self.assertEqual((g["x"], g["y"], g["rx"], g["ry"]), (30, 25, 27, 12))
        self.e.travel_to("fishing")
        self.e.render()
        rows = [y for y, row in enumerate(self.e.dotpad.matrix) if any(row[3:58])]
        lake = [y for y in rows if y > ROAD_BOTTOM]
        self.assertEqual((lake[0], lake[-1]), (13, 37))

    def test_exit_arrow_says_village_and_leads_there_without_casting(self):
        e = self.e
        e.resources["fishing_rod"] = 1
        for x, y in ((18, 1), (15, 0), (21, 3)):
            e.travel_to("fishing")
            e.render()
            obj = e.find_object(x, y)
            self.assertIsNotNone(obj, (x, y))
            self.assertEqual(e.get_object_tts(obj), "Village")
            self.assertEqual(obj["tts"], "Village. Go north.")
            self.assertEqual(e.get_hover_sfx(obj), "hover_navigation")
            attempts = e.fishing_attempts
            self.press(x, y)
            self.assertEqual(e.current_location, "town")
            self.assertEqual(e.fishing_attempts, attempts)

    def test_exit_works_without_a_rod(self):
        e = self.e
        e.resources["fishing_rod"] = 0
        e.travel_to("fishing")
        self.press(18, 1)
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
                # The nearest pin of the exit is farther than the "near" radius.
                dx = max(ZONE_LEFT - x, 0, x - ZONE_RIGHT)
                dy = max(ZONE_TOP - y, 0, y - ZONE_BOTTOM)
                self.assertGreater(math.hypot(dx, dy), e.config["fishing"]["near_radius"])


if __name__ == "__main__":
    unittest.main()
