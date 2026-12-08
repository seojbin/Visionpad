import tempfile
import unittest

from engine.config import load_config
from engine.core.engine import GameEngine


class FarmExitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.e = GameEngine(load_config("game"), save_dir=self.tmp.name)

    def press(self, x, y):
        self.e.pointer_down(x, y)
        self.e.pointer_up(x, y)

    def test_farm_has_tactile_exits_at_both_ends(self):
        e = self.e
        e.unlocked_plot_count = 6
        e.travel_to("farm")
        e.render()
        door_y = e.DOOR_ARROW_Y
        for x, label, place in ((1, "Pasture", "pasture"), (58, "Home", "home")):
            e.travel_to("farm")
            e.render()
            self.assertEqual(e.dotpad.matrix[door_y][x], 1)          # the arrow is raised
            obj = e.find_object(x, door_y)
            self.assertEqual(e.get_object_tts(obj), label)
            self.press(x, door_y)
            self.assertEqual(e.current_location, place)

    def test_farm_exits_sit_where_the_home_doorways_are_and_clear_the_plots(self):
        e = self.e
        e.unlocked_plot_count = 6
        rows = range(e.DOOR_ARROW_Y - 4, e.DOOR_ARROW_Y + 5)         # the arrow and two rows above and below
        e.render()                                                   # home
        home = [e.dotpad.matrix[y][:3] + e.dotpad.matrix[y][-3:] for y in rows]
        e.travel_to("farm")
        e.render()
        farm = [e.dotpad.matrix[y][:3] + e.dotpad.matrix[y][-3:] for y in rows]
        self.assertEqual(farm, home)
        self.assertTrue(any(map(any, farm)))                         # the arrows are there
        for y in rows:                                               # two lowered pins beside each arrow
            with self.subTest(row=y):
                self.assertEqual(e.dotpad.matrix[y][3:5], [0, 0])
                self.assertEqual(e.dotpad.matrix[y][55:57], [0, 0])

    def test_pasture_exit_leads_back_to_the_farm(self):
        e = self.e
        e.travel_to("pasture")
        e.render()
        door_y = e.DOOR_ARROW_Y                                      # same rows as the farm's and home's arrows
        self.assertEqual(e.dotpad.matrix[door_y][58], 1)
        self.assertEqual(e.dotpad.matrix[door_y][57], 1)             # arrow base column
        self.assertEqual(e.dotpad.matrix[door_y - 3][57], 0)         # no fence above or below the arrow
        self.assertEqual(e.dotpad.matrix[door_y + 3][57], 0)
        self.press(58, door_y)
        self.assertEqual(e.current_location, "farm")


if __name__ == "__main__":
    unittest.main()
