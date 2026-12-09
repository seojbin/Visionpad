"""Plot detail layout (user test 2): the gauge and the field above the divider, care icons in the
bottom row, no drawing between them."""
import tempfile
import unittest

from engine.config import load_config
from engine.core.engine import GameEngine
from engine.display.icons import DIVIDER_ROWS, SCENE_BOTTOM

STATES = {
    "empty": dict(seed_id=None),
    "sprout": dict(seed_id="carrot", growth=0),
    "growing, watered, fertilized": dict(seed_id="tomato", growth=1, watered=True, fertilized=True),
    "ready": dict(seed_id="potato", growth=9, watered=True, mature=True),
}


class PlotDetailLayoutTests(unittest.TestCase):
    def open(self, state):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        e = GameEngine(load_config("game"), save_dir=tmp.name)
        e.resources["fertilizer"] = 2
        e.farm_plots["plot_1"].update(state)
        e.current_location = "farm"
        e.perform_action("open_plot_detail:plot_1", {})
        self.assertEqual(e.current_page, "plot_detail")
        e.render()
        return e

    def test_scene_above_divider_and_icons_in_bottom_row(self):
        for name, state in STATES.items():
            with self.subTest(name):
                e = self.open(state)
                m = e.dotpad.matrix
                objects = e.get_objects()
                for obj in objects:
                    if obj["type"] == "care_button":
                        self.assertEqual((obj["width"], obj["height"]), (13, 11))
                        self.assertEqual(obj["y"] - obj["height"] // 2, 29)
                    elif obj["type"] in ("plot_detail_field", "growth_gauge"):
                        self.assertGreaterEqual(obj["y"] - obj["hit_height"] // 2, 0)
                        self.assertLessEqual(obj["y"] + obj["hit_height"] // 2, SCENE_BOTTOM)
                for y in DIVIDER_ROWS:
                    self.assertTrue(all(m[y]))
                for y in range(SCENE_BOTTOM + 1, 29):
                    if y not in DIVIDER_ROWS:
                        self.assertFalse(any(m[y]))
                # The field (the plot itself) keeps its outline: its bottom edge is the scene's last row.
                field = next(o for o in objects if o["type"] == "plot_detail_field")
                self.assertTrue(all(m[SCENE_BOTTOM][field["x"] - 20:field["x"] + 21]))

    def test_growing_crop_is_drawn_not_a_single_pin(self):
        e = self.open(STATES["growing, watered, fertilized"])
        field = next(o for o in e.get_objects() if o["type"] == "plot_detail_field")
        x, y = field["x"], field["y"]
        crop = [e.dotpad.matrix[row][col] for row in range(y - 2, y + 3) for col in range(x - 3, x + 4)]
        self.assertGreater(sum(crop), 5)
        self.assertEqual(e.find_object(x, y)["type"], "plot_detail_field")


if __name__ == "__main__":
    unittest.main()
