"""Icon grid pages fill from the bottom row up (engine/display/icons.py IconGrid.place, IconLayout.arrange):
the first icons take the bottom row, left to right, the next ones the row above. User test 2: lists that
started at the top row (seeds, Rowan's crops, shop goods) were hard to reach from the pad's lower edge."""
import tempfile
import unittest

from engine.config import load_config
from engine.core.engine import GameEngine
from engine.display.icons import IconGrid, IconLayout


def items(n):
    return [dict(id=f"item_{i}", type="resource") for i in range(n)]


class BottomFillTests(unittest.TestCase):
    def test_one_row_sits_on_the_bottom_row(self):
        placed = IconGrid().place(items(3), bottom=True)
        self.assertEqual([(o["grid_row"], o["grid_column"]) for o in placed], [(2, 0), (2, 1), (2, 2)])

    def test_the_bottom_row_fills_before_the_row_above(self):
        placed = IconGrid().place(items(6), bottom=True)
        self.assertEqual([(o["grid_row"], o["grid_column"]) for o in placed],
                         [(2, 0), (2, 1), (2, 2), (2, 3), (1, 0), (1, 1)])
        grid = IconGrid()
        self.assertEqual((placed[0]["x"], placed[0]["y"]), grid.slot(2, 0))
        self.assertEqual((placed[4]["x"], placed[4]["y"]), grid.slot(1, 0))

    def test_a_full_page_ends_at_the_top_row(self):
        placed = IconGrid().place(items(12), bottom=True)
        self.assertEqual(placed[-1]["grid_row"], 0)
        self.assertEqual(len({o["grid_slot"] for o in placed}), 12)

    def test_every_grid_page_fills_from_the_bottom(self):
        slots = [dict(id=f"save_{i}", type="save_slot") for i in range(2)]
        placed = IconLayout().arrange("load_game", slots, 60, 40)
        self.assertEqual({o["grid_row"] for o in placed}, {2})

    def test_seed_selection_starts_on_the_bottom_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            e = GameEngine(load_config("game"), save_dir=tmp)
            e.detail_plot_id = next(iter(e.farm_plots))
            e.set_page("seed_select")
            seeds = [o for o in e.get_objects() if o.get("type") == "seed"]
            self.assertTrue(seeds)
            self.assertEqual(seeds[0]["grid_row"], 2)
            self.assertEqual(seeds[0]["grid_column"], 0)


if __name__ == "__main__":
    unittest.main()
