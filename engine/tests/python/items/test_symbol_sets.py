"""Symbol sets (engine/items SymbolSet, engine/display/icons.py SYMBOL_SETS): other drawings of the same
symbols, used only by the inventory's item entries (engine/config/game.json interaction.inventory.symbol_set)."""
import json
import random
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from engine.config import load_config
from engine.core.engine import GameEngine
from engine.display import tactile
from engine.display.icons import (SMALL_SYMBOLS, SYMBOL_ALIASES, SYMBOL_SETS, SYMBOLS, IconGrid,
                                  symbol_rows)
from engine.items import SymbolSet, style_of
from engine.tools import tactile_audit
from game.inventory.feature import USABLE_SYMBOL

ROOT = Path(__file__).resolve().parents[4]
TEST2 = ROOT / "usertest" / "usertest2" / "data" / "test2.js"


def frozen_narrow():
    """User test 2's narrow icon frame as it was run (usertest/usertest2/data/test2.js, read only; built
    at 56acdce+, committed as 42e3fa6): {dots, cells, objects}, the 12 symbol names in slot order, and
    whether every cell has the double_side frame (top and bottom rows, both vertical sides doubled)."""
    text = TEST2.read_text(encoding="utf-8")
    data = json.loads(text[text.index("=") + 1:text.rstrip().rindex(";")])
    narrow = data["icons"]["narrow"]
    names = [m["symbol"] for m in data["iconMeanings"]]
    double_side = all(cell[0] == cell[-1] == "1" * len(cell[0])
                      and all(row[0] == row[1] == row[-2] == row[-1] == "1" for row in cell)
                      for cell in narrow["cells"])
    return narrow, names, double_side


def pins(rows):
    """The raised pins of a drawing relative to its centre, as draw_icon_pattern places them."""
    if not rows:
        return frozenset()
    width, height = max(map(len, rows)), len(rows)
    return frozenset((x - width // 2, y - height // 2) for y, row in enumerate(rows)
                     for x, value in enumerate(row) if value == "1")


def inside(obj, x, y):
    """(x, y) is inside the object's box, not on its edge. An inventory tab's box (13 x 7) is its symbol's
    rows, with no top or bottom edge (browser-style tabs, game/inventory draw_tab): every row counts."""
    if obj.get("type") == "inventory_tab":
        return abs(x - obj["x"]) < obj["width"] // 2 and abs(y - obj["y"]) <= obj["height"] // 2
    return abs(x - obj["x"]) < obj["width"] // 2 and abs(y - obj["y"]) < obj["height"] // 2


def interior(dots, obj):
    """The raised pins inside an object's box, relative to its centre."""
    return frozenset((x - obj["x"], y - obj["y"]) for y, row in enumerate(dots) for x, value in enumerate(row)
                     if value and inside(obj, x, y))


def engine_with(symbol_set, tmp):
    return GameEngine(tactile_audit.game_config(symbol_set), save_dir=tmp)


class SymbolSetTableTests(unittest.TestCase):
    def test_one_table_per_set_and_big_is_the_game_table(self):
        self.assertEqual(set(SYMBOL_SETS), set(SymbolSet))
        self.assertIs(SYMBOL_SETS[SymbolSet.BIG], SYMBOLS)
        self.assertEqual(load_config("game")["interaction"]["inventory"]["symbol_set"], "big")

    def test_a_set_holds_only_drawings_it_changes(self):
        for symbol_set, drawings in SYMBOL_SETS.items():
            if symbol_set == SymbolSet.BIG:
                continue
            for name, rows in drawings.items():
                with self.subTest(set=symbol_set, symbol=name):
                    self.assertIn(name, SYMBOLS)                  # a known symbol, not an alias
                    self.assertNotEqual(rows, SYMBOLS[name])

    def test_missing_symbols_fall_back_to_big(self):
        for symbol_set, drawings in SYMBOL_SETS.items():
            for name in SYMBOLS:
                with self.subTest(set=symbol_set, symbol=name):
                    self.assertEqual(symbol_rows(name, symbol_set), drawings.get(name, SYMBOLS[name]))
        self.assertNotIn("arrow_left", SMALL_SYMBOLS)
        self.assertEqual(symbol_rows("arrow_left", SymbolSet.SMALL), SYMBOLS["arrow_left"])
        self.assertEqual(symbol_rows("check", SymbolSet.NARROW), SYMBOLS["check"])
        self.assertEqual(symbol_rows("material", SymbolSet.SMALL), ())
        self.assertEqual(symbol_rows("no_such_symbol", SymbolSet.SMALL), ())

    def test_retired_names_resolve_in_every_set(self):
        for symbol_set in SymbolSet:
            for old, new in SYMBOL_ALIASES.items():
                with self.subTest(set=symbol_set, old=old):
                    self.assertEqual(symbol_rows(old, symbol_set), symbol_rows(new, symbol_set))
        self.assertEqual(symbol_rows("rowan", "small"), SMALL_SYMBOLS["person"])

    def test_an_unknown_set_name_is_refused(self):
        with self.assertRaises(ValueError):
            symbol_rows("seed", "huge")
        config = load_config("game")
        config["interaction"]["inventory"]["symbol_set"] = "huge"
        with tempfile.TemporaryDirectory() as tmp, \
                self.assertRaisesRegex(ValueError, r"interaction\.inventory\.symbol_set.*'huge'.*'big', 'narrow', 'small'"):
            GameEngine(config, save_dir=tmp)

    def test_every_drawing_fits_inside_a_frame_and_follows_the_symbol_rules(self):
        """At most 9x7 (one lowered pin inside the 13x11 frame), at least 3 pins across, no large fill,
        one object (except the coin's centre pin), and no two symbols of a set alike."""
        for symbol_set in SymbolSet:
            drawn = {name: symbol_rows(name, symbol_set) for name in SYMBOLS if SYMBOLS[name]}
            self.assertEqual(len(set(drawn.values())), len(drawn), f"two symbols share a drawing in {symbol_set}")
            for name, rows in drawn.items():
                with self.subTest(set=symbol_set, symbol=name):
                    matrix = [[c == "1" for c in r] for r in rows]
                    self.assertLessEqual(len(rows), 7)
                    self.assertLessEqual(max(map(len, rows)), 9)
                    self.assertGreaterEqual(max(len(rows), max(map(len, rows))), 3)
                    self.assertLessEqual(tactile.largest_solid_square(matrix), tactile.MAX_SOLID_SIDE)
                    if name != "coin":
                        self.assertEqual(len(tactile.components(matrix)[1]), 1)


class InventoryUsesTheSetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def test_every_inventory_entry_uses_its_category_symbol_in_the_chosen_set(self):
        for symbol_set in SymbolSet:
            e = engine_with(symbol_set, self.temp.name)
            self.assertEqual(e.inventory_symbol_set, symbol_set)
            for item in e.registry.items.all():
                item.store.add(e, 1)
            e.set_page("inventory")
            e.get_inventory_objects()
            for page in range(e.inventory_page_count):
                e.inventory_page = page
                for obj in e.get_inventory_objects():
                    if obj["type"] != "resource":
                        continue
                    item = e.registry.items.get(obj["id"].removeprefix("inventory_"))
                    frame, symbol = style_of(item)
                    spec = e.icons.spec(obj)
                    rows = spec.pattern or e.icons.PATTERNS.get(spec.symbol, ())
                    with self.subTest(set=symbol_set, item=item.id):
                        self.assertEqual((spec.frame, spec.symbol), (frame, symbol or "material"))
                        expected = USABLE_SYMBOL if item.select else symbol_rows(symbol, symbol_set) if symbol else ()
                        self.assertEqual(rows, expected)

    def render_all(self, symbol_set):
        """Pins and objects of every tactile_audit scenario, with fixed random draws and clock."""
        clock = [1000.0]

        def tick():
            clock[0] += 0.001
            return clock[0]
        result = {}
        with mock.patch.object(time, "monotonic", tick), mock.patch.object(time, "time", tick):
            for name, setup in tactile_audit.all_scenarios():
                random.seed(1)
                clock[0] = 1000.0
                e = engine_with(symbol_set, self.temp.name)
                random.seed(2)
                try:
                    setup(e)
                except tactile_audit.PageMissing:
                    continue
                e.render()
                result[name] = (e.current_page, e.dotpad.to_list(), e.get_objects())
        return result

    def test_the_setting_changes_only_inventory_item_and_tab_pins(self):
        items = engine_with(SymbolSet.BIG, self.temp.name).registry.items
        big = self.render_all(SymbolSet.BIG)
        self.assertIn("page flower_seeds", big)
        self.assertIn("shop: buy (stocked)", big)
        for symbol_set in (SymbolSet.NARROW, SymbolSet.SMALL):
            other = self.render_all(symbol_set)
            self.assertEqual(set(other), set(big))
            changed = set()
            for name, (page, dots, objects) in big.items():
                _, other_dots, other_objects = other[name]
                with self.subTest(set=symbol_set, scenario=name):
                    self.assertEqual(other_objects, objects)
                    if other_dots == dots:
                        continue
                    changed.add(name)
                    self.assertEqual(page, "inventory")
                    # Every changed pin lies inside an item entry's frame or a tab's box (never on them).
                    boxes = [o for o in objects if o.get("type") in ("resource", "inventory_tab")]
                    for y, row in enumerate(dots):
                        for x, value in enumerate(row):
                            if value != other_dots[y][x]:
                                self.assertTrue(any(inside(o, x, y) for o in boxes), (x, y))
                    # Each tab now shows its symbol in the set's drawing.
                    for tab in (o for o in objects if o.get("type") == "inventory_tab"):
                        self.assertEqual(interior(other_dots, tab), pins(symbol_rows(tab["symbol"], symbol_set)),
                                         tab["id"])
            # A page changes exactly when one of its items or tabs has a symbol whose pins the set
            # changes (NARROW's mineral is BIG's without its two empty side columns: the same pins).
            redrawn = {symbol for symbol in SYMBOLS if pins(symbol_rows(symbol, symbol_set)) != pins(SYMBOLS[symbol])}
            expected = {name for name, (_, _, objects) in big.items()
                        if any((o.get("type") == "resource" and o["id"].startswith("inventory_")
                                and style_of(items.get(o["id"].removeprefix("inventory_")))[1] in redrawn)
                               or (o.get("type") == "inventory_tab" and o["symbol"] in redrawn)
                               for o in objects)}
            self.assertEqual(changed, expected)
            owned = {name for name in big if name.startswith("inventory, every item owned")}
            self.assertGreaterEqual(len(owned), 8)
            self.assertTrue(owned & changed)


# The game's person when user test 2's narrow frame was frozen (commit 42e3fa6): bottom open. The narrow rule keeps
# the game's drawing for a symbol at most 7 wide, and the game closed the person's bottom afterwards
# (user test 2, SYMBOLS 'person'); NARROW follows the game, so only this drawing differs from the version.
PERSON_AT_42E3FA6 = ('0011100', '0011100', '0011100', '0001000', '0111110', '1000001', '1000001')


class NarrowMatchesUsertest2Tests(unittest.TestCase):
    """The NARROW drawings are the ones user test 2 showed in its narrow icon frame
    (usertest/usertest2/data/test2.js): drawn in that frame (vertical sides doubled), the 12-symbol page
    matches pin for pin, with the person as the game drew it then (PERSON_AT_42E3FA6)."""
    def test_narrow_drawings_match_the_frozen_version(self):
        frozen, names, double_side = frozen_narrow()
        self.assertTrue(double_side)
        self.assertEqual(len(names), 12)
        grid = IconGrid()
        with tempfile.TemporaryDirectory() as tmp:
            e = engine_with(SymbolSet.NARROW, tmp)
            e.dotpad.clear()
            cells = []
            for index, name in enumerate(names):
                row, column = divmod(index, grid.columns)
                cx, cy = grid.slot(row, column)
                x0, y0 = cx - grid.width // 2, cy - grid.height // 2
                for x in range(x0, x0 + grid.width):
                    e.dotpad.set_dot(x, y0)
                    e.dotpad.set_dot(x, y0 + grid.height - 1)
                for x in (x0, x0 + 1, x0 + grid.width - 2, x0 + grid.width - 1):
                    for y in range(y0, y0 + grid.height):
                        e.dotpad.set_dot(x, y)
                rows = symbol_rows(name, SymbolSet.NARROW)
                if name == "person":
                    self.assertNotIn("person", SYMBOL_SETS[SymbolSet.NARROW])
                    self.assertEqual(rows, SYMBOLS["person"])
                    self.assertEqual([(a == b) for a, b in zip(rows, PERSON_AT_42E3FA6)], [True] * 6 + [False])
                    rows = PERSON_AT_42E3FA6
                e.draw_icon_pattern(cx, cy, rows)
                self.assertEqual(f"{max(map(len, rows))}x{len(rows)}", frozen["objects"][index]["size"], name)
            dots = ["".join("1" if v else "0" for v in row) for row in e.dotpad.to_list()]
            for index in range(len(names)):
                row, column = divmod(index, grid.columns)
                cx, cy = grid.slot(row, column)
                x0, y0 = cx - grid.width // 2, cy - grid.height // 2
                cells.append([line[x0:x0 + grid.width] for line in dots[y0:y0 + grid.height]])
        self.assertEqual(cells, frozen["cells"])
        self.assertEqual(dots, frozen["dots"])


if __name__ == "__main__":
    unittest.main()
