import random
import tempfile
import unittest

from engine.config import load_config
from engine.core.engine import GameEngine
from game.mining.feature import EXIT_ARROW, EXIT_ZONE, overlaps_exit_zone

ZONE_LEFT, ZONE_TOP, ZONE_RIGHT, ZONE_BOTTOM = EXIT_ZONE


def is_arrow_pin(x, y):
    return x <= 2 and 33 <= y <= 37


class MineExitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.e = GameEngine(load_config("game"), save_dir=self.tmp.name)
        self.mining = self.e.registry.features["mining"]

    def press(self, x, y):
        self.e.pointer_down(x, y)
        self.e.pointer_up(x, y)

    def test_exit_arrow_is_raised_in_the_bottom_left_corner(self):
        e = self.e
        e.travel_to("mine")
        e.render()
        corner = ["".join(str(v) for v in row[0:3]) for row in e.dotpad.matrix[33:38]]
        self.assertEqual(tuple(corner), EXIT_ARROW)
        for y in range(ZONE_TOP, ZONE_BOTTOM + 1):              # nothing else in the exit corner
            for x in range(ZONE_LEFT, ZONE_RIGHT + 1):
                if not is_arrow_pin(x, y):
                    self.assertEqual(e.dotpad.matrix[y][x], 0, (x, y))

    def test_exit_arrow_says_village_and_leads_there(self):
        e = self.e
        for x, y in ((1, 35), (0, 33), (4, 38)):
            e.travel_to("mine")
            e.render()
            obj = e.find_object(x, y)
            self.assertIsNotNone(obj, (x, y))
            self.assertEqual(e.get_object_tts(obj), "Village")
            self.assertEqual(e.get_hover_sfx(obj), "hover_navigation")
            self.press(x, y)
            self.assertEqual(e.current_location, "town")
            self.assertEqual(e.current_page, "town")

    def test_keyboard_exit_still_leads_to_the_village(self):
        e = self.e
        e.travel_to("mine")
        e.navigate_key("left")
        self.assertEqual(e.current_location, "town")

    def test_no_rock_is_ever_placed_in_the_exit_corner(self):
        e = self.e
        limit = int(e.config["mine"]["daily_rock_limit"])
        for seed in range(500):
            random.seed(seed)
            self.mining.regenerate()
            with self.subTest(seed=seed):
                self.assertEqual(len(e.mine_rocks), limit)
                for rock in e.mine_rocks:
                    self.assertFalse(overlaps_exit_zone(rock["left"], rock["top"], rock["width"], rock["height"]),
                                     rock)

    def test_rendered_rocks_keep_two_lowered_pins_from_the_exit_hitbox(self):
        e = self.e
        e.travel_to("mine")
        hitbox = next(o for o in e.get_objects() if o["id"] == "mine_exit")
        right = int(hitbox["x"] + hitbox["hit_width"] / 2)      # last hit column (5)
        top = round(hitbox["y"] - hitbox["hit_height"] / 2)      # first hit row (31)
        for seed in range(60):
            random.seed(seed)
            self.mining.regenerate()
            e.render()
            with self.subTest(seed=seed):
                for y in range(top - 2, e.dotpad.height):
                    for x in range(0, right + 3):
                        if not is_arrow_pin(x, y):
                            self.assertEqual(e.dotpad.matrix[y][x], 0, (x, y))

    def test_older_save_with_a_rock_in_the_corner_loads_without_it(self):
        state = {"mine_rocks": [
            {"id": "a", "left": 2, "top": 30, "width": 10, "height": 10, "hits": 0},
            {"id": "b", "left": 17, "top": 30, "width": 10, "height": 10, "hits": 1},
            {"id": "c", "left": 0, "top": 15, "width": 10, "height": 10, "hits": 0},
        ]}
        self.mining.migrate(state, self.e)
        self.assertEqual([r["id"] for r in state["mine_rocks"]], ["b", "c"])


if __name__ == "__main__":
    unittest.main()
