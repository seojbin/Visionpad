"""Icon frame style outside the inventory (engine/config/game.json interaction.icons.frame_style): menus,
the shop, the guide and the menu row under a scene draw their icon grid in that style
(engine/display/icons.py IconRenderer.page_area); icons off the grid and the inventory keep their own."""
import tempfile
import unittest

from engine.config import load_config
from engine.core.engine import GameEngine
from engine.display.icons import DIVIDER_ROWS, IconGrid
from engine.items import FrameStyle


def engine(tmp, style=None):
    config = load_config("game")
    if style is not None:
        config.setdefault("interaction", {}).setdefault("icons", {})["frame_style"] = str(style)
    return GameEngine(config, save_dir=tmp)


def column(dots, x, top, bottom):
    return all(dots[y][x] for y in range(top, bottom + 1))


class IconFrameStyleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def test_the_default_is_lattice(self):
        self.assertEqual(load_config("game")["interaction"]["icons"]["frame_style"], "lattice")
        config = load_config("game")
        del config["interaction"]["icons"]
        self.assertEqual(GameEngine(config, save_dir=self.temp.name).icon_frame_style, FrameStyle.LATTICE)

    def test_an_unknown_style_stops_the_game_at_load(self):
        with self.assertRaisesRegex(ValueError, r"interaction\.icons\.frame_style.*unknown frame style"):
            engine(self.temp.name, "grid")

    def test_double_side_is_refused_for_the_big_symbols(self):
        with self.assertRaisesRegex(ValueError, r"interaction\.icons\.frame_style: 'double_side'.*crop \(9 pins\)"):
            engine(self.temp.name, FrameStyle.DOUBLE_SIDE)

    def test_lattice_on_a_menu_page_draws_lines_between_cells_and_no_frames(self):
        e = engine(self.temp.name, FrameStyle.LATTICE)
        e.set_page("guide")
        e.render()
        dots = e.dotpad.to_list()
        grid = IconGrid()
        # The guide fills the two bottom rows (filled from the bottom up): vertical lines in every
        # column gap over both rows, one row line between them.
        for x in (14, 29, 44):
            self.assertTrue(column(dots, x, 15, 39), x)
        self.assertTrue(all(dots[27][x] for x in range(1, 59)))
        # No outer border: the edge columns of the first cell (bottom left) stay lowered.
        x, y = grid.slot(2, 0)
        self.assertFalse(any(dots[yy][x - 6] for yy in range(y - 5, y + 6)))

    def test_lattice_under_a_scene_keeps_to_the_menu_row(self):
        e = engine(self.temp.name, FrameStyle.LATTICE)
        e.set_page("home")
        e.render()
        dots = e.dotpad.to_list()
        for x in (14, 29, 44):
            self.assertTrue(column(dots, x, 29, 39), x)
            self.assertFalse(dots[DIVIDER_ROWS[-1] + 1][x], x)   # one lowered row under the divider

    def test_single_keeps_every_frame(self):
        e = engine(self.temp.name, FrameStyle.SINGLE)
        e.set_page("guide")
        e.render()
        dots = e.dotpad.to_list()
        self.assertFalse(column(dots, 14, 15, 39))
        x, y = IconGrid().slot(2, 0)
        self.assertTrue(all(dots[yy][x - 6] for yy in range(y - 5, y + 6)))
        self.assertIsNone(e.icons.page_area(e.get_objects()))

    def test_an_icon_off_the_grid_keeps_its_frame(self):
        e = engine(self.temp.name, FrameStyle.LATTICE)
        e.set_page("minimap")
        e.render()
        button = next(o for o in e.get_objects() if o.get("type") == "guide_button")
        self.assertIsNone(e.icons.page_area(e.get_objects()))
        dots = e.dotpad.to_list()
        left = button["x"] - (button["width"] - 1) // 2
        top, bottom = button["y"] - (button["height"] - 1) // 2, button["y"] + (button["height"] - 1) // 2
        self.assertTrue(column(dots, left, top, bottom))

    def test_the_inventory_follows_its_own_setting(self):
        config = load_config("game")
        config["interaction"]["inventory"]["frame_style"] = "single"
        e = GameEngine(config, save_dir=self.temp.name)
        e.set_page("inventory")
        e.render()
        self.assertIsNone(e.icons.page_area(e.get_objects()))
        self.assertEqual(e.inventory_frame_style, FrameStyle.SINGLE)
        self.assertEqual(e.icon_frame_style, FrameStyle.LATTICE)


if __name__ == "__main__":
    unittest.main()
