"""Inventory grid layouts (game/inventory/feature.py GRIDS), chosen by engine/config/game.json
interaction.inventory.grid: the default, unknown names, and that the setting changes only inventory pins."""
import random
import tempfile
import time
import unittest
from unittest import mock

from engine.config import load_config
from engine.core.engine import GameEngine
from engine.tools import tactile_audit
from game.inventory.feature import DEFAULT_GRID, GRIDS


class GridSettingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def test_the_default_is_2x4_and_both_layouts_exist(self):
        self.assertEqual(load_config("game")["interaction"]["inventory"]["grid"], "2x4")
        self.assertEqual(DEFAULT_GRID, "2x4")
        self.assertEqual(list(GRIDS), ["2x4", "2x3"])
        self.assertEqual({g: GRIDS[g].per_page for g in GRIDS}, {"2x4": 8, "2x3": 6})
        config = load_config("game")
        del config["interaction"]["inventory"]["grid"]
        e = GameEngine(config, save_dir=self.temp.name)               # missing: the default
        self.assertEqual(e.inventory_grid, "2x4")
        self.assertIs(e.registry.features["inventory"].grid, GRIDS["2x4"])

    def test_an_unknown_grid_name_stops_the_game_at_load(self):
        for name in ("3x3", "2X4", "", None):
            with self.subTest(name=name):
                config = load_config("game")
                config["interaction"]["inventory"]["grid"] = name
                with self.assertRaisesRegex(ValueError, r"interaction\.inventory\.grid.*unknown grid.*'2x4', '2x3'"):
                    GameEngine(config, save_dir=self.temp.name)

    def test_the_grid_is_not_saved(self):
        e = GameEngine(tactile_audit.game_config(grid="2x3"), save_dir=self.temp.name)
        self.assertNotIn("inventory_grid", e.registry.owners)
        snapshot = e.snapshot()
        self.assertNotIn("inventory_grid", snapshot)
        self.assertNotIn("2x3", repr(snapshot))


class GridChangesOnlyInventoryPinsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def render_all(self, grid):
        """Pins of every tactile_audit scenario, with fixed random draws and clock (egg collecting)."""
        clock = [1000.0]

        def tick():
            clock[0] += 0.001
            return clock[0]
        result = {}
        with mock.patch.object(time, "monotonic", tick), mock.patch.object(time, "time", tick):
            for name, setup in tactile_audit.all_scenarios(grid):
                random.seed(1)
                clock[0] = 1000.0
                e = GameEngine(tactile_audit.game_config(grid=grid), save_dir=self.temp.name)
                random.seed(2)
                try:
                    setup(e)
                except tactile_audit.PageMissing:
                    continue
                e.render()
                result[name] = (e.current_page, e.dotpad.to_list(), e.timepad.to_list())
        return result

    def test_the_setting_changes_only_inventory_pins(self):
        wide, narrow = self.render_all("2x4"), self.render_all("2x3")
        self.assertIn("egg collecting", wide)
        others = [name for name, (page, _, _) in wide.items() if page != "inventory"]
        self.assertGreaterEqual(len(others), 40)
        for name in others:
            with self.subTest(scenario=name):
                self.assertEqual(narrow[name], wide[name])
        inventory = [name for name, (page, _, _) in wide.items() if page == "inventory" and name in narrow]
        self.assertGreaterEqual(len(inventory), 5)
        for name in inventory:
            with self.subTest(scenario=name):
                self.assertNotEqual(narrow[name][1], wide[name][1])
        self.assertGreater(sum(1 for _, (page, _, _) in narrow.items() if page == "inventory"),
                           sum(1 for _, (page, _, _) in wide.items() if page == "inventory"))


if __name__ == "__main__":
    unittest.main()
