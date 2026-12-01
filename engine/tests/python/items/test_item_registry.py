"""Item definitions (engine/items): enums, Store paths into engine state, the registry and reg.item."""
import tempfile
import types
import unittest

from engine.config import load_config
from engine.core.engine import GameEngine
from engine.core.registry import Feature, Registry
from engine.items import (Action, CATEGORY_STYLE, Category, Frame, ItemDef, ItemRegistry, Store, Style,
                          style_of)
from engine.display.icons import SYMBOLS


def item(item_id, category=Category.PRODUCT, **kw):
    return ItemDef(id=item_id, label=item_id.title(), category=category, store=Store("resources", item_id), **kw)


class EnumTests(unittest.TestCase):
    def test_category_order_is_the_inventory_order(self):
        self.assertEqual([c.name for c in Category],
                         ["GOLD", "USABLE", "SUPPLY", "FOOD", "SEED", "CROP", "FISH", "MINERAL", "TOOL", "PRODUCT"])

    def test_enum_values_are_strings(self):
        self.assertEqual(Category.FOOD, "food")
        self.assertEqual(Action.USE, "use")
        self.assertEqual(set(Frame), {Frame.SINGLE, Frame.DOUBLE})

    def test_every_category_has_a_style_with_a_known_symbol(self):
        self.assertEqual(set(CATEGORY_STYLE), set(Category))
        for category, style in CATEGORY_STYLE.items():
            with self.subTest(category=category):
                self.assertIsInstance(style, Style)
                self.assertIn(style.frame, Frame)
                self.assertTrue(style.symbol is None or style.symbol in SYMBOLS)
                self.assertGreaterEqual(style.page, 1)

    def test_style_of_uses_item_overrides_first(self):
        self.assertEqual(style_of(Category.MINERAL), (Frame.SINGLE, "mineral"))
        self.assertEqual(style_of(item("a", Category.MINERAL)), (Frame.SINGLE, "mineral"))
        self.assertEqual(style_of(item("b", Category.MINERAL, symbol="coin")), (Frame.SINGLE, "coin"))
        self.assertEqual(style_of(item("c", Category.SUPPLY, frame=Frame.DOUBLE, symbol="")), (Frame.DOUBLE, None))
        self.assertEqual(style_of(item("d", Category.SUPPLY, frame=Frame.DOUBLE)), (Frame.DOUBLE, "tool"))


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.engine = types.SimpleNamespace(resources={"coin": 5, "seeds": {"tomato": 2}}, flower_seeds=1)

    def test_top_level_attribute(self):
        store = Store("flower_seeds")
        self.assertEqual(store.path, ("flower_seeds",))
        self.assertEqual(store.get(self.engine), 1)
        store.add(self.engine, 2)
        self.assertEqual(self.engine.flower_seeds, 3)

    def test_dict_key_and_nested_key(self):
        Store("resources", "coin").add(self.engine, -2)
        self.assertEqual(self.engine.resources["coin"], 3)
        tomato = Store("resources", "seeds", "tomato")
        self.assertEqual(tomato.get(self.engine), 2)
        tomato.add(self.engine, 1)
        self.assertEqual(self.engine.resources["seeds"]["tomato"], 3)

    def test_missing_key_counts_as_zero_and_add_creates_it(self):
        carrot = Store("resources", "seeds", "carrot")
        self.assertEqual(carrot.get(self.engine), 0)
        carrot.add(self.engine, 4)
        self.assertEqual(self.engine.resources["seeds"], {"tomato": 2, "carrot": 4})

    def test_store_is_hashable_and_compares_by_path(self):
        self.assertEqual(Store("resources", "coin"), Store("resources", "coin"))
        self.assertEqual(len({Store("a"), Store("a"), Store("b")}), 2)
        with self.assertRaises(ValueError):
            Store()
        with self.assertRaises(ValueError):
            Store("resources", "")


class ItemRegistryTests(unittest.TestCase):
    def test_queries(self):
        items = ItemRegistry()
        items.add(item("wood", order=2))
        items.add(item("egg", order=1))
        items.add(item("wool", order=1))
        items.add(item("stone", Category.MINERAL))
        self.assertEqual([i.id for i in items.all()], ["wood", "egg", "wool", "stone"])
        self.assertEqual([i.id for i in items.by_category(Category.PRODUCT)], ["egg", "wool", "wood"])
        self.assertEqual([i.id for i in items.by_category("mineral")], ["stone"])
        self.assertEqual(items.get("stone").category, Category.MINERAL)
        self.assertIsNone(items.get("nothing"))
        self.assertIn("egg", items)
        self.assertEqual(len(items), 4)

    def test_duplicate_ids_raise(self):
        items = ItemRegistry()
        items.add(item("wood"), owner="home")
        with self.assertRaisesRegex(ValueError, "home"):
            items.add(item("wood", Category.MINERAL), owner="mining")

    def test_only_item_definitions(self):
        with self.assertRaises(TypeError):
            ItemRegistry().add({"id": "wood"})


class RegItemTests(unittest.TestCase):
    def test_reg_item_records_the_owner(self):
        class One(Feature):
            name = "one"
            def register(self, reg):
                reg.item(item("wood"))

        class Two(Feature):
            name = "two"
            def register(self, reg):
                reg.item(item("wood"))

        registry = Registry.build(object(), [One])
        self.assertEqual(registry.items.owners["wood"], "one")
        with self.assertRaises(ValueError):
            Registry.build(object(), [One, Two])

    def test_the_game_registry_holds_items_but_saves_do_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            e = GameEngine(load_config("game"), save_dir=tmp)
            self.assertIsInstance(e.registry.items, ItemRegistry)
            self.assertNotIn("items", e.snapshot())


if __name__ == "__main__":
    unittest.main()
