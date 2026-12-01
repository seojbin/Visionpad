"""Item icons take their frame and symbol from the item registry and CATEGORY_STYLE (engine/items)."""
import tempfile
import unittest

from engine.config import load_config
from engine.core.engine import GameEngine
from engine.display.icons import FRAMES, IconRenderer
from engine.items import CATEGORY_STYLE, Category, Frame, style_of


class ItemIconTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.e = GameEngine(load_config("game"), save_dir=self.temp.name)

    def test_one_drawing_per_frame_style_and_no_retired_names(self):
        self.assertEqual(set(FRAMES), set(Frame))
        self.assertFalse(hasattr(IconRenderer, "ALIASES"))
        obj = dict(x=10, y=10, width=12, height=10)
        for name in ("ellipse", "quest_rectangle"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.e.icons.frame(obj, name)

    def test_food_and_usable_keep_the_double_frame_without_a_symbol(self):
        for category in (Category.FOOD, Category.USABLE):
            self.assertEqual(style_of(category), (Frame.DOUBLE, None))
        for category in set(Category) - {Category.FOOD, Category.USABLE}:
            self.assertEqual(CATEGORY_STYLE[category].frame, Frame.SINGLE)
        for item_id in ("special_feed", "plant_nutrient", "medicine"):
            self.assertEqual(style_of(self.e.registry.items.get(item_id)), (Frame.DOUBLE, None))

    def test_every_inventory_entry_is_drawn_in_its_item_style(self):
        e = self.e
        for item in e.registry.items.all():
            item.store.add(e, 1)
        e.inventory_hide_zero_items = False
        e.set_page("inventory")
        seen = set()
        e.get_inventory_objects()  # sets inventory_page_count
        for page in range(e.inventory_page_count):
            e.inventory_page = page
            for obj in e.get_inventory_objects():
                if obj["type"] != "resource":
                    continue
                item = e.registry.items.get(obj["id"].removeprefix("inventory_"))
                frame, symbol = style_of(item)
                spec = e.icons.spec(obj)
                with self.subTest(item=item.id):
                    self.assertEqual((spec.frame, spec.symbol), (frame, symbol or "material"))
                seen.add(item.id)
        self.assertEqual(seen, {item.id for item in e.registry.items.all()})

    def test_shop_kinds_that_are_items_declare_a_category(self):
        kinds = self.e.registry.shop_categories
        self.assertEqual(kinds["seed"], Category.SEED)
        self.assertEqual(kinds["flower_seed"], Category.SEED)
        self.assertEqual(kinds["food"], Category.FOOD)
        self.assertEqual(kinds["animal_product"], Category.PRODUCT)
        self.assertNotIn("roulette", kinds)
        self.assertNotIn("animal", kinds)


if __name__ == "__main__":
    unittest.main()
