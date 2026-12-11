"""Roads carry on from one scene to the next: the east-west road (lines on rows 12 and 14, centred on
Rendering.DOOR_ARROW_Y) through Pasture, Farm, Home and Village, the north-south road (lines at x 17 and
19) from the Mine through the Village to the Fishing lake, with an exit arrow on the pad edge at each
road end, two lowered pins past it."""
import tempfile
import unittest

from engine.config import load_config
from engine.core.engine import GameEngine

LEFT_ARROW = ('001', '011', '111', '011', '001')
RIGHT_ARROW = ('100', '110', '111', '110', '100')
UP_ARROW = ('00100', '01110', '11111')
DOWN_ARROW = ('11111', '01110', '00100')


class ConnectedRoadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.e = GameEngine(load_config("game"), save_dir=self.tmp.name)

    def show(self, place):
        self.e.travel_to(place)
        self.e.render()
        return self.e.dotpad.matrix

    @staticmethod
    def block(m, left, top, width, height):
        return tuple("".join(str(v) for v in row[left:left + width]) for row in m[top:top + height])

    def assert_east_west_road(self, m, west, east):
        for x in range(west, east + 1):
            self.assertEqual((m[12][x], m[13][x], m[14][x]), (1, 0, 1), x)

    def assert_north_south_road(self, m, top, bottom):
        for y in range(top, bottom + 1):
            self.assertEqual(m[y][16:21], [0, 1, 0, 1, 0], y)

    def test_door_arrows_share_the_road_row(self):
        self.assertEqual(self.e.DOOR_ARROW_Y, 13)

    def test_east_west_road(self):
        m = self.show("pasture")
        self.assertEqual(self.block(m, 57, 11, 3, 5), RIGHT_ARROW)
        self.assert_east_west_road(m, 30, 54)
        for name in ("farm", "home"):
            with self.subTest(scene=name):
                m = self.show(name)
                self.assertEqual(self.block(m, 0, 11, 3, 5), LEFT_ARROW)
                self.assertEqual(self.block(m, 57, 11, 3, 5), RIGHT_ARROW)
                self.assert_east_west_road(m, 5, 54)
                for y in (12, 14):                       # two lowered pins between road and arrows
                    self.assertEqual(m[y][3:5] + m[y][55:57], [0, 0, 0, 0])
        m = self.show("town")
        self.assertEqual(self.block(m, 0, 11, 3, 5), LEFT_ARROW)
        self.assertEqual(m[12][3:5] + m[14][3:5], [0, 0, 0, 0])
        for x in range(5, 29):
            if x not in (17, 18, 19):                    # open at the crossroads
                self.assertEqual((m[12][x], m[14][x]), (1, 1), x)

    def test_north_south_road(self):
        m = self.show("town")
        self.assertEqual(self.block(m, 16, 0, 5, 3), UP_ARROW)
        self.assertEqual(self.block(m, 16, 37, 5, 3), DOWN_ARROW)
        for y in range(5, 35):
            if y not in (12, 13, 14):                    # open at the crossroads
                self.assertEqual((m[y][17], m[y][19]), (1, 1), y)
        m = self.show("mine")
        self.assertEqual(self.block(m, 16, 37, 5, 3), DOWN_ARROW)
        self.assert_north_south_road(m, 27, 34)
        m = self.show("fishing")
        self.assertEqual(self.block(m, 16, 0, 5, 3), UP_ARROW)
        self.assert_north_south_road(m, 5, 11)

    def test_full_screen_scenes_have_no_divider_or_menu_row(self):
        for place in ("town", "pasture"):
            with self.subTest(scene=place):
                m = self.show(place)
                self.assertFalse(all(m[26]) or all(m[27]))
                self.assertFalse([o for o in self.e.get_objects() if not o.get("skip_grid")])

    def test_exits_lead_to_the_next_scene(self):
        e = self.e
        for start, (x, y), end in (("town", (18, 1), "mine"), ("town", (18, 38), "fishing"),
                                   ("town", (1, 13), "home"), ("mine", (18, 38), "town"),
                                   ("fishing", (18, 1), "town"), ("pasture", (58, 13), "farm"),
                                   ("farm", (1, 13), "pasture"), ("farm", (58, 13), "home"),
                                   ("home", (1, 13), "farm"), ("home", (58, 13), "town")):
            with self.subTest(start=start, end=end):
                e.travel_to(start)
                e.render()
                e.pointer_down(x, y)
                e.pointer_up(x, y)
                self.assertEqual(e.current_location, end)


if __name__ == "__main__":
    unittest.main()
