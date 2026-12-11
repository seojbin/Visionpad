"""Every item the inventory listed is a registered item with the same id, label, store and action
(engine/items), and the inventory pages are built from the registry."""
import shutil
import tempfile
import unittest
from pathlib import Path

from engine.config import load_config
from engine.core.engine import GameEngine
from engine.items import CATEGORY_STYLE, Action, Category
from engine.paths import ROOT

FIXTURE = ROOT / "engine" / "tests" / "fixtures" / "saves" / "v1_day1_farm_started.json"
GOLD, USABLE, SUPPLY, FOOD, SEED, CROP, FISH, MINERAL, TOOL, PRODUCT = Category

# Recorded from the inventory.items rows before the inventory was built from the registry:
# (id, label, category, store path, selection action). Registration order.
ITEMS = [
    ('animal_feed', 'Animal Feed', SUPPLY, ('pasture_goods', 'animal_feed'), ''),
    ('egg', 'Egg', PRODUCT, ('pasture_goods', 'egg'), ''),
    ('wool', 'Wool', PRODUCT, ('pasture_goods', 'wool'), ''),
    ('seed_morning_glory', 'Morning glory seeds', SEED, ('flower_seeds',), ''),
    ('seed_sunflower', 'Sunflower seeds', SEED, ('flower_seed_stock', 'sunflower'), ''),
    ('seed_orchid', 'Orchid seeds', SEED, ('flower_seed_stock', 'orchid'), ''),
    ('coin', 'Gold', GOLD, ('resources', 'coin'), ''),
    ('wood', 'Wood', PRODUCT, ('resources', 'wood'), ''),
    ('stone', 'Stone', MINERAL, ('resources', 'stone'), ''),
    ('copper', 'Copper', MINERAL, ('resources', 'copper'), ''),
    ('iron', 'Iron', MINERAL, ('resources', 'iron'), ''),
    ('diamond', 'Diamond', MINERAL, ('resources', 'diamond'), ''),
    ('pickaxe', 'Pickaxe', TOOL, ('resources', 'pickaxe'), ''),
    ('fishing_rod', 'Fishing rod', TOOL, ('resources', 'fishing_rod'), ''),
    ('sardine', 'Sardine', FISH, ('resources', 'fish', 'sardine'), ''),
    ('carp', 'Carp', FISH, ('resources', 'fish', 'carp'), ''),
    ('mackerel', 'Mackerel', FISH, ('resources', 'fish', 'mackerel'), ''),
    ('bass', 'Bass', FISH, ('resources', 'fish', 'bass'), ''),
    ('catfish', 'Catfish', FISH, ('resources', 'fish', 'catfish'), ''),
    ('flounder', 'Flounder', FISH, ('resources', 'fish', 'flounder'), ''),
    ('salmon', 'Salmon', FISH, ('resources', 'fish', 'salmon'), ''),
    ('rainbow_trout', 'Rainbow trout', FISH, ('resources', 'fish', 'rainbow_trout'), ''),
    ('food_tomato_carrot_stew', 'Tomato carrot stew', FOOD, ('resources', 'foods', 'tomato_carrot_stew'), 'use_food:tomato_carrot_stew'),
    ('food_potato_tomato_soup', 'Potato tomato soup', FOOD, ('resources', 'foods', 'potato_tomato_soup'), 'use_food:potato_tomato_soup'),
    ('food_vegetable_fritters', 'Vegetable fritters', FOOD, ('resources', 'foods', 'vegetable_fritters'), 'use_food:vegetable_fritters'),
    ('food_grilled_fish', 'Grilled fish', FOOD, ('resources', 'foods', 'grilled_fish'), 'use_food:grilled_fish'),
    ('food_fish_stew', 'Fish stew', FOOD, ('resources', 'foods', 'fish_stew'), 'use_food:fish_stew'),
    ('food_fried_fish', 'Fried fish', FOOD, ('resources', 'foods', 'fried_fish'), 'use_food:fried_fish'),
    ('food_rowan_soup', "Rowan's soup", FOOD, ('resources', 'foods', 'rowan_soup'), 'use_food:rowan_soup'),
    ('food_fried_egg', 'Fried egg', FOOD, ('resources', 'foods', 'fried_egg'), 'use_food:fried_egg'),
    ('food_rowan_special_red', "Rowan's red soup", FOOD, ('resources', 'foods', 'rowan_special_red'), 'use_food:rowan_special_red'),
    ('food_rowan_special_yellow', "Rowan's yellow soup", FOOD, ('resources', 'foods', 'rowan_special_yellow'), 'use_food:rowan_special_yellow'),
    ('food_rowan_special_fish', "Rowan's fish soup", FOOD, ('resources', 'foods', 'rowan_special_fish'), 'use_food:rowan_special_fish'),
    ('food_grilled_fish_low', 'Simple Grilled fish', FOOD, ('resources', 'foods', 'grilled_fish_low'), 'use_food:grilled_fish_low'),
    ('food_grilled_fish_medium', 'Ordinary Grilled fish', FOOD, ('resources', 'foods', 'grilled_fish_medium'), 'use_food:grilled_fish_medium'),
    ('food_grilled_fish_high', 'Luxurious Grilled fish', FOOD, ('resources', 'foods', 'grilled_fish_high'), 'use_food:grilled_fish_high'),
    ('food_fish_stew_low', 'Simple Fish stew', FOOD, ('resources', 'foods', 'fish_stew_low'), 'use_food:fish_stew_low'),
    ('food_fish_stew_medium', 'Ordinary Fish stew', FOOD, ('resources', 'foods', 'fish_stew_medium'), 'use_food:fish_stew_medium'),
    ('food_fish_stew_high', 'Luxurious Fish stew', FOOD, ('resources', 'foods', 'fish_stew_high'), 'use_food:fish_stew_high'),
    ('food_fried_fish_low', 'Simple Fried fish', FOOD, ('resources', 'foods', 'fried_fish_low'), 'use_food:fried_fish_low'),
    ('food_fried_fish_medium', 'Ordinary Fried fish', FOOD, ('resources', 'foods', 'fried_fish_medium'), 'use_food:fried_fish_medium'),
    ('fertilizer', 'Fertilizer', SUPPLY, ('resources', 'fertilizer'), ''),
    ('seed_tomato', 'Tomato seeds', SEED, ('resources', 'seeds', 'tomato'), ''),
    ('seed_carrot', 'Carrot seeds', SEED, ('resources', 'seeds', 'carrot'), ''),
    ('seed_potato', 'Potato seeds', SEED, ('resources', 'seeds', 'potato'), ''),
    ('crop_tomato', 'Tomato crops', CROP, ('resources', 'crops', 'tomato'), ''),
    ('crop_carrot', 'Carrot crops', CROP, ('resources', 'crops', 'carrot'), ''),
    ('crop_potato', 'Potato crops', CROP, ('resources', 'crops', 'potato'), ''),
    ('dog_voucher', 'Dog adoption voucher', USABLE, ('roulette_goods', 'dog_voucher'), 'prize:dog_voucher'),
    ('cat_voucher', 'Cat adoption voucher', USABLE, ('roulette_goods', 'cat_voucher'), 'prize:cat_voucher'),
    ('gold_pickaxe', 'Gold pickaxe kit', USABLE, ('roulette_goods', 'gold_pickaxe'), 'prize:gold_pickaxe'),
    ('gold_rod', 'Gold fishing rod kit', USABLE, ('roulette_goods', 'gold_rod'), 'prize:gold_rod'),
    ('special_feed', 'Special feed', SUPPLY, ('roulette_goods', 'special_feed'), 'prize:special_feed'),
    ('plant_nutrient', 'Plant nutrient', SUPPLY, ('roulette_goods', 'plant_nutrient'), 'prize:plant_nutrient'),
    ('medicine', 'Pet medicine', SUPPLY, ('roulette_goods', 'medicine'), 'prize:medicine'),
]


class ItemMapTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.engine = GameEngine(load_config("game"), save_dir=self.temp.name)

    def stock(self):
        """Distinct counts in every store, so a store pointing at the wrong key would show."""
        for n, item in enumerate(self.engine.registry.items.all(), 1):
            item.store.add(self.engine, n)

    def shown(self):
        """{item id: (label, count, action)} over every inventory page."""
        e = self.engine
        e.set_page("inventory")
        e.inventory_page = 0
        e.get_inventory_objects()
        result = {}
        for page in range(e.inventory_page_count):
            e.inventory_page = page
            for obj in e.get_inventory_objects():
                if obj["type"] == "resource":
                    result[obj["id"].removeprefix("inventory_")] = (obj["label"], obj["count"], obj["action"])
        return result

    def test_the_registry_matches_the_recorded_items(self):
        items = self.engine.registry.items.all()
        self.assertEqual(len(items), 55)
        self.assertEqual([(i.id, i.label, i.category, i.store.path, i.select) for i in items], ITEMS)
        for item in items:
            with self.subTest(item=item.id):
                kind = item.select.split(":")[0]
                self.assertEqual(item.action, {"": Action.NONE, "use_food": Action.EAT, "prize": Action.USE}[kind])

    def test_fresh_engine_shows_gold_and_its_starting_items(self):
        e = self.engine
        expected = {i.id: (i.label, i.store.get(e), i.select) for i in e.registry.items.all()
                    if i.store.get(e) > 0 or i.id == "coin"}
        self.assertEqual(self.shown(), expected)

    def test_every_stocked_item_is_shown_with_its_count(self):
        self.stock()
        e = self.engine
        self.assertEqual(self.shown(), {i.id: (i.label, i.store.get(e), i.select) for i in e.registry.items.all()})

    def test_v1_save_fixture(self):
        shutil.copyfile(FIXTURE, Path(self.temp.name) / "save_fixture.json")
        e = self.engine
        e.open_load_game()
        self.assertEqual(e.load_game("save_fixture")["tts"], "Game loaded. Day 1. Home.")
        self.assertEqual(e.registry.items.get("coin").store.get(e), 52)
        self.assertEqual(self.shown(), {i.id: (i.label, i.store.get(e), i.select) for i in e.registry.items.all()
                                        if i.store.get(e) > 0 or i.id == "coin"})

    def test_categories_hold_the_expected_items(self):
        by = lambda c: [i.id for i in self.engine.registry.items.by_category(c)]
        self.assertEqual(by(GOLD), ["coin"])
        self.assertEqual(by(USABLE), ["dog_voucher", "cat_voucher", "gold_pickaxe", "gold_rod"])
        self.assertEqual(by(SUPPLY), ["fertilizer", "animal_feed", "special_feed", "plant_nutrient", "medicine"])
        self.assertEqual(by(FOOD), ["food_" + key for key in self.engine.config["recipes"]])
        self.assertEqual(by(SEED), ["seed_tomato", "seed_carrot", "seed_potato",
                                    "seed_morning_glory", "seed_sunflower", "seed_orchid"])
        self.assertEqual(by(CROP), ["crop_tomato", "crop_carrot", "crop_potato"])
        self.assertEqual(by(FISH), list(self.engine.config["fishing"]["fish"]))
        self.assertEqual(by(MINERAL), ["stone", "copper", "iron", "diamond"])
        self.assertEqual(by(TOOL), ["pickaxe", "fishing_rod"])
        self.assertEqual(by(PRODUCT), ["wood", "egg", "wool"])


class InventoryPageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.engine = GameEngine(load_config("game"), save_dir=self.temp.name)
        self.engine.set_page("inventory")

    def pages(self):
        e = self.engine
        e.inventory_page = 0
        e.get_inventory_objects()
        result = []
        for page in range(e.inventory_page_count):
            e.inventory_page = page
            result.append([o["id"].removeprefix("inventory_") for o in e.get_inventory_objects()
                           if o["type"] == "resource"])
        return result

    def use_grid(self, grid):
        """A fresh engine on the inventory with interaction.inventory.grid set (game/inventory GRIDS)."""
        config = load_config("game")
        config["interaction"]["inventory"]["grid"] = grid
        self.engine = GameEngine(config, save_dir=self.temp.name)
        self.engine.set_page("inventory")
        return self.engine

    def test_full_inventory_page_order(self):
        # Four tabs: food (gold first), seeds and crops, fish and minerals, tools; eight items a page
        # in the 2x4 grid (default), six in 2x3.
        for grid, size in (("2x4", 8), ("2x3", 6)):
            with self.subTest(grid=grid):
                e = self.use_grid(grid)
                for item in e.registry.items.all():
                    item.store.add(e, 1)
                by = lambda c: [i.id for i in e.registry.items.by_category(c)]
                tabs = [by(GOLD) + by(FOOD), by(SEED) + by(CROP), by(FISH) + by(MINERAL),
                        by(USABLE) + by(SUPPLY) + by(TOOL) + by(PRODUCT)]
                self.assertEqual(self.pages(), [tab[i:i + size] for tab in tabs for i in range(0, len(tab), size)])

    def test_pages_hold_eight_in_two_rows_of_four_under_the_tabs(self):
        # 2x4: eight in their own 13 x 13 frames, rows y 17 and 32; 2x3: six in their own frames, rows y 19 and 33.
        for grid, size, rows, columns in (("2x4", 8, {17, 32}, 4), ("2x3", 6, {19, 33}, 3)):
            with self.subTest(grid=grid):
                e = self.use_grid(grid)
                for item in e.registry.items.all():
                    item.store.add(e, 1)
                for page in range(len(self.pages())):
                    e.inventory_page = page
                    objects = e.get_objects()                           # placed on the grid
                    slots = [(o["x"], o["y"]) for o in objects if o["type"] == "resource"]
                    self.assertLessEqual(len(slots), size)
                    self.assertLessEqual({y for _, y in slots}, rows)
                    self.assertLessEqual(len({x for x, _ in slots}), columns)
                    self.assertEqual([(o["x"], o["y"]) for o in objects if o["type"] == "inventory_tab"],
                                     [(7, 3), (22, 3), (37, 3), (52, 3)])  # the tab strip, in both

    def test_empty_items_and_empty_groups_are_hidden(self):
        e = self.engine
        e.resources["seeds"].update(dict.fromkeys(e.resources["seeds"], 0))
        e.resources["crops"].update(dict.fromkeys(e.resources["crops"], 0))
        e.resources["fertilizer"] = 0
        e.resources["fish"]["carp"] = 2
        self.assertEqual(self.pages(), [["coin"], ["carp"]])

    def test_gold_alone_when_nothing_else_is_owned(self):
        e = self.engine
        for item in e.registry.items.all():
            item.store.add(e, -item.store.get(e))
        self.assertEqual(self.pages(), [["coin"]])

    def test_every_category_has_a_page_group(self):
        from game.inventory.feature import TABS
        self.assertEqual(sorted({s.page for s in CATEGORY_STYLE.values()}), [1, 2, 3, 4])
        self.assertEqual(sorted(TABS), [1, 2, 3, 4])


if __name__ == "__main__":
    unittest.main()
