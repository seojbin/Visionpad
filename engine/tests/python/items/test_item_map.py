"""Every inventory entry is a registered item with the same id, label and count (engine/items)."""
import shutil
import tempfile
import unittest
from pathlib import Path

from engine.config import load_config
from engine.core.engine import GameEngine
from engine.items import Action, Category
from engine.paths import ROOT

FIXTURE = ROOT / "engine" / "tests" / "fixtures" / "saves" / "v1_day1_farm_started.json"

# The old inventory row kind of each category ("material" covers wood, egg and wool; prize goods
# used kind "food" to get the double frame).
OLD_KINDS = {
    Category.GOLD: {"coin"}, Category.USABLE: {"food"}, Category.SUPPLY: {"fertilizer", "tool", "food"},
    Category.FOOD: {"food"}, Category.SEED: {"seed"}, Category.CROP: {"crop"}, Category.FISH: {"fish"},
    Category.MINERAL: {"stone", "copper", "iron", "diamond"}, Category.TOOL: {"pickaxe", "tool"},
    Category.PRODUCT: {"material"},
}


class ItemMapTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.engine = GameEngine(load_config("game"), save_dir=self.temp.name)
        self.engine.inventory_hide_zero_items = False

    def compare(self):
        e = self.engine
        rows = {row["id"]: row for row in e.registry.collect("inventory.items")}
        items = {item.id: item for item in e.registry.items.all()}
        self.assertEqual(len(rows), 55)
        self.assertEqual(sorted(items), sorted(rows))
        for item_id, row in rows.items():
            item = items[item_id]
            with self.subTest(item=item_id):
                self.assertEqual(item.label, row["label"])
                self.assertEqual(item.store.get(e), row["count"])
                self.assertEqual(item.select, row.get("action", ""))
                self.assertEqual(item.action, {"": Action.NONE, "use_food": Action.EAT, "prize": Action.USE}[
                    row.get("action", "").split(":")[0]])
                self.assertIn(row["kind"], OLD_KINDS[item.category])
                self.assertEqual(item.ref, row.get("recipe_id") or row.get("seed_id") or "")
                self.assertEqual(item.hint(e) if item.hint else "", row.get("extra_tts", ""))

    def test_fresh_engine(self):
        self.compare()

    def test_every_count_comes_from_its_store(self):
        """Distinct counts in every store, so a store pointing at the wrong key would show."""
        for n, item in enumerate(self.engine.registry.items.all(), 1):
            item.store.add(self.engine, n)
        self.compare()

    def test_v1_save_fixture(self):
        shutil.copyfile(FIXTURE, Path(self.temp.name) / "save_fixture.json")
        self.engine.open_load_game()
        self.assertEqual(self.engine.load_game("save_fixture")["tts"], "Game loaded. Day 1. Home.")
        self.compare()

    def test_categories_hold_the_expected_items(self):
        by = lambda c: [i.id for i in self.engine.registry.items.by_category(c)]
        self.assertEqual(by(Category.GOLD), ["coin"])
        self.assertEqual(by(Category.USABLE), ["dog_voucher", "cat_voucher", "gold_pickaxe", "gold_rod"])
        self.assertEqual(by(Category.SUPPLY), ["fertilizer", "animal_feed", "special_feed", "plant_nutrient", "medicine"])
        self.assertEqual(len(by(Category.FOOD)), len(self.engine.config["recipes"]))
        self.assertEqual(by(Category.SEED), ["seed_tomato", "seed_carrot", "seed_potato",
                                             "seed_morning_glory", "seed_sunflower", "seed_orchid"])
        self.assertEqual(by(Category.CROP), ["crop_tomato", "crop_carrot", "crop_potato"])
        self.assertEqual(by(Category.FISH), list(self.engine.config["fishing"]["fish"]))
        self.assertEqual(by(Category.MINERAL), ["stone", "copper", "iron", "diamond"])
        self.assertEqual(by(Category.TOOL), ["pickaxe", "fishing_rod"])
        self.assertEqual(by(Category.PRODUCT), ["wood", "egg", "wool"])


if __name__ == "__main__":
    unittest.main()
