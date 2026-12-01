"""The shop and Rowan's requests find items by category (engine/items), not by kind strings."""
import tempfile
import unittest

from engine.config import load_config
from engine.core.engine import GameEngine
from engine.items import Category
from game.village.quests import RowanQuests

# Rowan's request catalog before it was built from categories: (token, label, grade), in order.
# The order matters: the daily request is random.choice over it.
CATALOG = [
    ('crop:tomato', 'Tomato', 'low'),
    ('crop:carrot', 'Carrot', 'low'),
    ('crop:potato', 'Potato', 'low'),
    ('fish:sardine', 'Sardine', 'low'),
    ('fish:carp', 'Carp', 'medium'),
    ('fish:mackerel', 'Mackerel', 'low'),
    ('fish:bass', 'Bass', 'low'),
    ('fish:catfish', 'Catfish', 'medium'),
    ('fish:flounder', 'Flounder', 'medium'),
    ('fish:salmon', 'Salmon', 'high'),
    ('fish:rainbow_trout', 'Rainbow trout', 'high'),
    ('mineral:stone', 'Stone', 'low'),
    ('mineral:copper', 'Copper', 'medium'),
    ('mineral:iron', 'Iron', 'high'),
    ('animal_product:egg', 'Egg', 'low'),
    ('animal_product:wool', 'Wool', 'medium'),
    ('food:tomato_carrot_stew', 'Tomato carrot stew', 'medium'),
    ('food:potato_tomato_soup', 'Potato tomato soup', 'medium'),
    ('food:vegetable_fritters', 'Vegetable fritters', 'medium'),
    ('food:fried_egg', 'Fried egg', 'high'),
    ('food:grilled_fish_low', 'Simple Grilled fish', 'high'),
    ('food:grilled_fish_medium', 'Ordinary Grilled fish', 'high'),
    ('food:grilled_fish_high', 'Luxurious Grilled fish', 'high'),
    ('food:fish_stew_low', 'Simple Fish stew', 'high'),
    ('food:fish_stew_medium', 'Ordinary Fish stew', 'high'),
    ('food:fish_stew_high', 'Luxurious Fish stew', 'high'),
    ('food:fried_fish_low', 'Simple Fried fish', 'high'),
    ('food:fried_fish_medium', 'Ordinary Fried fish', 'high'),
]


class CategoryUserTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.e = GameEngine(load_config("game"), save_dir=self.temp.name)
        self.quests = RowanQuests(self.e.registry.features["village"])

    def test_rowan_catalog_is_unchanged(self):
        catalog = self.quests.catalog()
        self.assertEqual([(t, v["label"], v["grade"]) for t, v in catalog.items()], CATALOG)
        for token, entry in catalog.items():
            with self.subTest(token=token):
                self.assertIs(self.e.registry.items.get(entry["item"].id), entry["item"])
                bucket, key = entry["item"].store.location(self.e)
                self.assertIs(entry["bucket"], bucket)
                self.assertEqual(token.split(":")[1], key)

    def test_submitting_and_prizes_use_the_item_store(self):
        e = self.e
        e.rowan_stage = "all_done"
        e.rowan_daily = dict(day=e.day, item="animal_product:wool", completed=False)
        e.pasture_goods["wool"] = 2
        self.quests.submit("animal_product:wool")
        self.assertEqual(e.pasture_goods["wool"], 1)
        self.assertTrue(e.rowan_daily["completed"])

    def test_tools_counter_holds_tool_kinds_and_animals(self):
        shop = self.e.registry.features["shop"]
        tools = {row[0] for row in shop.purchase_rows(True)}
        general = {row[0] for row in shop.purchase_rows(False)}
        self.assertEqual(tools, {"pickaxe", "fishing_rod", "animal"})
        self.assertFalse(tools & general)
        self.assertEqual(self.e.registry.shop_categories["pickaxe"], Category.TOOL)


if __name__ == "__main__":
    unittest.main()
