"""The icon lab lists every pattern table and draws frames exactly as the game's icon code does."""
import sys
import tempfile
import unittest
from pathlib import Path

from pydantic import ValidationError

from engine.config import load_config
from engine.core.engine import GameEngine
from engine.display.dotpad import DotPad
from engine.display.icons import IconGrid, IconRenderer
from engine.server.routes import icon_lab


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.entries = icon_lab.catalog()

    def test_lists_shared_feature_and_config_patterns_once(self):
        entries = self.entries
        groups = {entry["group"] for entry in entries}
        self.assertIn("shared icons", groups)
        self.assertIn("flowers · FLOWER_STAGE_PATTERNS", groups)
        self.assertIn("game.json · recipes", groups)
        shared = [entry for entry in entries if entry["name"] == "coin"]
        self.assertEqual(len(shared), 1, "aliases of IconRenderer.PATTERNS must not repeat it")
        keys = [(entry["group"], entry["name"]) for entry in entries]
        self.assertEqual(len(keys), len(set(keys)), "a table imported into another module is listed once")
        for entry in entries:
            if entry.get("frame_only"):
                self.assertEqual(entry["rows"], [], entry)
                self.assertEqual(IconRenderer.PATTERNS[entry["name"]], (), entry)
            else:
                self.assertTrue(icon_lab.is_rows(entry["rows"]), entry)

    def test_material_is_frame_only(self):
        material = [entry for entry in self.entries if entry["name"] == "material"]
        self.assertEqual(len(material), 1)
        self.assertTrue(material[0].get("frame_only"))
        self.assertEqual([e["name"] for e in self.entries if e.get("frame_only")], ["material"])

    def test_pet_drawings_are_the_ones_the_game_draws(self):
        from game.pets import shapes
        drawn = {e["name"]: e["rows"] for e in self.entries if e["group"] == "pets · shapes.drawing"}
        expected = {f"{s}/{p}": list(shapes.drawing(s, p)) for s in shapes.DETAIL for p in shapes.POSES}
        self.assertEqual(drawn, expected)
        self.assertNotIn("pets · DETAIL_PATTERNS", {e["group"] for e in self.entries},
                         "the pet page draws shapes.drawing, not the plain silhouettes")
        from game.pets.patterns import ICON_PATTERNS
        icons = {e["name"]: e["rows"] for e in self.entries if e["group"] == "pets · ICON_PATTERNS"}
        self.assertEqual(icons, {k: list(v) for k, v in ICON_PATTERNS.items()})

    def test_prize_starburst_is_listed_and_drawn_by_the_shop(self):
        from game.shop.feature import PRIZE_PATTERN, Shop
        prize = [e for e in self.entries if e["group"] == "shop · PRIZE_PATTERN"]
        self.assertEqual([(e["name"], e["rows"]) for e in prize], [("prize", list(PRIZE_PATTERN))])
        self.assertEqual(Shop.item_pattern(None, {"shop_kind": "roulette"}), PRIZE_PATTERN)


class RenderTests(unittest.TestCase):
    def test_grid_matches_icon_renderer(self):
        # Slot positions and sizes are the engine's (IconGrid), drawn by the engine's IconRenderer.
        rows = list(IconRenderer.PATTERNS["coin"])
        result = icon_lab.compose(icon_lab.RenderRequest(layout="grid", items=[{"name": "coin", "rows": rows}] * 2))
        placed = IconGrid().place([{"id": "a"}, {"id": "b"}], 60, 40)
        self.assertEqual([(s["x"], s["y"], s["width"], s["height"]) for s in result["slots"]],
                         [(o["x"], o["y"], o["width"], o["height"]) for o in placed])

        class Host:
            dotpad = DotPad(60, 40)
            draw_icon_pattern = icon_lab.Rendering.draw_icon_pattern
        host = Host()
        icons = IconRenderer(host)
        for obj in placed:
            icons.frame(obj)
            host.draw_icon_pattern(obj["x"], obj["y"], rows)
        self.assertEqual(result["dots"], host.dotpad.to_list())

    def test_single_without_frame_is_only_the_pattern(self):
        result = icon_lab.compose(icon_lab.RenderRequest(layout="single", frame="none", items=[{"rows": ["1"]}]))
        self.assertEqual(sum(map(sum, result["dots"])), 1)
        self.assertEqual(result["dots"][20][30], 1)
        self.assertEqual((result["time_width"], result["time_height"]), (40, 4))

    def test_frame_choices_are_none_plus_every_frame_style(self):
        from engine.items import Frame
        values = [choice["value"] for choice in icon_lab.frame_choices()]
        self.assertEqual(values, ["none"] + [frame.value for frame in Frame])

    def test_each_frame_style_is_drawn_by_frames(self):
        from engine.display.icons import FRAMES
        from engine.items import Frame
        rows = list(IconRenderer.PATTERNS["coin"])
        for frame in Frame:
            with self.subTest(frame=frame):
                result = icon_lab.compose(icon_lab.RenderRequest(frame=frame.value, items=[{"rows": rows}]))
                pad = DotPad(60, 40)
                grid = IconGrid()       # a game symbol gets the game's own slot size
                obj = {"x": 30, "y": 20, "width": grid.width, "height": grid.height}
                self.assertEqual([(s["width"], s["height"]) for s in result["slots"]], [(grid.width, grid.height)])
                FRAMES[frame](pad, obj)
                icon_lab.Rendering.draw_icon_pattern(type("Host", (), {"dotpad": pad})(), 30, 20, rows)
                self.assertEqual(result["dots"], pad.to_list())
        with self.assertRaises(ValidationError):
            icon_lab.RenderRequest(frame="triple")

    def test_rule_check_passes_a_game_symbol(self):
        result = icon_lab.compose(icon_lab.RenderRequest(items=[{"name": "coin", "rows": list(IconRenderer.PATTERNS["coin"])}]))
        self.assertEqual(result["problems"], [])

    def test_rule_check_reports_a_filled_symbol_touching_its_frame(self):
        grid = IconGrid()
        # Solid across the whole slot interior: no lowered pin left between the symbol and its frame.
        solid = ["1" * (grid.width - 2)] * (grid.height - 2)
        result = icon_lab.compose(icon_lab.RenderRequest(items=[{"name": "block", "rows": solid}], layout="grid"))
        problems = "\n".join(result["problems"])
        self.assertRegex(problems, r"filled area at \(\d+, \d+\) larger than 4x4")
        self.assertIn("touches a line or frame", problems)
        # One pin smaller on every side keeps the gap to the frame but is still a filled area.
        solid = ["1" * (grid.width - 4)] * (grid.height - 4)
        result = icon_lab.compose(icon_lab.RenderRequest(items=[{"name": "block", "rows": solid}], layout="grid"))
        problems = "\n".join(result["problems"])
        self.assertRegex(problems, r"filled area at \(\d+, \d+\) larger than 4x4")
        self.assertNotIn("touches", problems)
        # Without a frame it is checked like a scene shape: its own box, fill ratio included.
        result = icon_lab.compose(icon_lab.RenderRequest(frame="none", items=[{"name": "block", "rows": ["1" * 10] * 8}]))
        problems = "\n".join(result["problems"])
        self.assertIn("filled area", problems)
        self.assertIn("block: 100% of its interior is raised", problems)

    def test_single_frame_grows_with_a_large_drawing_and_keeps_a_gap(self):
        from game.pets import shapes
        rows = list(shapes.drawing("cat", "standing"))
        result = icon_lab.compose(icon_lab.RenderRequest(items=[{"name": "cat", "rows": rows}]))
        self.assertFalse([p for p in result["problems"] if "touches" in p], result["problems"])

    def test_rule_check_counts_symbols_per_page(self):
        names = ["seed", "crop", "fish", "mineral", "tool", "coin"]
        items = [{"name": n, "rows": list(IconRenderer.PATTERNS[n])} for n in names]
        result = icon_lab.compose(icon_lab.RenderRequest(layout="grid", items=items))
        self.assertEqual(result["problems"], ["6 different icon symbols on one page (at most 5)"])
        result = icon_lab.compose(icon_lab.RenderRequest(layout="grid", items=items[:5]))
        self.assertEqual(result["problems"], [])

    def test_rejects_rows_that_are_not_dots(self):
        with self.assertRaises(ValidationError):
            icon_lab.RenderRequest(items=[{"rows": ["0120"]}])
        with self.assertRaises(ValidationError):
            icon_lab.RenderRequest(items=[{"rows": ["1"]}] * 13)



# tactile.audit's messages for a drawing that is filled: a solid area larger than 4x4 (the detail sheep's
# legs) or, for a scene shape, too much of its interior raised (the scene sheep is about half raised).
FILLED_SHEEP = (r"filled area at \(\d+, \d+\) larger than 4x4"
                r"|sheep: \d+% of its interior is raised; draw it as an outline with a lowered interior")


class AuditAgreementTests(unittest.TestCase):
    """The lab's rule check is tactile_audit's: same settings, same exemptions (tactile_audit.page_problems,
    filled_exemption), and a drawing gets an exemption only where the game draws it with one."""
    def setUp(self):
        self.rows = {(e["group"], e["name"]): e["rows"] for e in icon_lab.catalog()}

    def check(self, group, name, frame="none", entry=True, rows=None):
        rows = rows or self.rows[(group, name)]
        return icon_lab.compose(icon_lab.RenderRequest(frame=frame, items=[
            {"name": name, "rows": rows, "entry": (group, name) if entry else None}]))

    def test_refactored_check_still_passes_every_game_page(self):
        from engine.tools import tactile_audit
        self.assertEqual(tactile_audit.run(out=lambda line: None), 0)

    def test_woolly_sheep_is_exempt_as_in_the_game_and_not_as_a_plain_pattern(self):
        for group in ("pasture · SCENE_PATTERNS", "pasture · DETAIL_PATTERNS"):
            for frame in ("none", "rectangle"):
                with self.subTest(group=group, frame=frame):
                    result = self.check(group, "sheep", frame)
                    self.assertEqual(result["problems"], [])
                    self.assertIn("is filled_by_design", result["exemptions"][0])
            with self.subTest(group=group, plain=True):
                plain = self.check(group, "sheep", entry=False)
                self.assertRegex("\n".join(plain["problems"]), FILLED_SHEEP)
                self.assertEqual(plain["exemptions"], [])

    def test_an_edited_catalog_drawing_loses_its_exemption(self):
        rows = list(self.rows[("pasture · SCENE_PATTERNS", "sheep")])
        rows[0] = ("1" if rows[0][0] == "0" else "0") + rows[0][1:]
        result = self.check("pasture · SCENE_PATTERNS", "sheep", rows=rows)
        self.assertEqual(result["exemptions"], [])
        self.assertRegex("\n".join(result["problems"]), FILLED_SHEEP)

    def test_framed_icons_are_not_fill_checked_as_in_the_audit(self):
        # tactile_audit checks framed icons for isolation only (fill_types=ISOLATED_TYPES).
        for group, name in (("flowers · FLOWER_STAGE_PATTERNS", "flower"), ("pasture · ICON_PATTERNS", "sheep")):
            with self.subTest(name=name):
                self.assertEqual(self.check(group, name, frame="rectangle", entry=False)["problems"], [])

    def test_a_bad_pattern_still_fails_with_a_catalog_name(self):
        result = self.check("pasture · SCENE_PATTERNS", "sheep", rows=["1" * 9] * 7)
        self.assertIn("filled area", "\n".join(result["problems"]))


class ReloadTests(unittest.TestCase):
    def tearDown(self):
        icon_lab.reload_game_code()     # leave fresh modules for the other tests

    def test_reload_picks_up_an_edited_pattern(self):
        import importlib.util
        from unittest import mock
        from game.shop import feature as shop
        # Reload re-reads the source files; stand in for an edit by compiling an edited copy of the
        # shop module when it is imported again, so the test never writes to the repository.
        spec = importlib.util.find_spec("game.shop.feature")
        source = spec.loader.get_source(spec.name)
        edited = source.replace(repr(shop.PRIZE_PATTERN), repr(("1",)), 1)
        self.assertNotEqual(source, edited)
        loader = type(spec.loader)
        original = loader.get_code

        def get_code(self, name):
            return compile(edited, spec.origin, "exec") if name == spec.name else original(self, name)
        with mock.patch.object(loader, "get_code", get_code):
            result = icon_lab.reload_game_code()
        self.assertGreater(result["items"], 0)
        self.assertIsNot(sys.modules[spec.name], shop)
        prize = [e["rows"] for e in icon_lab.catalog() if e["group"] == "shop · PRIZE_PATTERN"]
        self.assertEqual(prize, [["1"]])

    def test_reload_drops_cached_bytecode(self):
        # An edit saved within the same second at the same size leaves a .pyc that still looks valid.
        import types
        with tempfile.TemporaryDirectory() as folder:
            cached = Path(folder) / "probe.cpython.pyc"
            cached.write_bytes(b"stale")
            probe = types.ModuleType("game._icon_lab_probe")
            probe.__cached__ = str(cached)
            sys.modules[probe.__name__] = probe
            icon_lab.reload_game_code()
            self.assertNotIn(probe.__name__, sys.modules)
            self.assertFalse(cached.exists())

    def test_reload_rebuilds_the_item_registry(self):
        before = icon_lab.lab_engine()
        icon_lab.reload_game_code()
        after = icon_lab.lab_engine()
        self.assertIsNot(before, after)
        self.assertEqual(sorted(e["item"] for e in icon_lab.item_catalog()),
                         sorted(item.id for item in after.registry.items.all()))


class ItemTests(unittest.TestCase):
    """Items are drawn by the game's own code path: a fresh engine's IconRenderer and inventory page."""
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.engine = GameEngine(load_config("game"), save_dir=self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def game_icon(self, item_id, x, y):
        self.engine.dotpad.clear()
        grid = IconGrid()
        drawn = self.engine.icons.draw({"type": "resource", "id": f"inventory_{item_id}",
                                        "x": x, "y": y, "width": grid.width, "height": grid.height})
        self.assertTrue(drawn, item_id)
        return self.engine.dotpad.to_list()

    def test_lists_every_registered_item_by_category(self):
        entries = icon_lab.item_catalog()
        registered = self.engine.registry.items
        self.assertEqual(sorted(e["item"] for e in entries), sorted(item.id for item in registered.all()))
        for entry in entries:
            item = registered.get(entry["item"])
            self.assertEqual(entry["group"], f"items · {item.category}")
            self.assertEqual(entry["name"], item.label)

    def test_lab_output_equals_icon_renderer_for_every_item(self):
        for item in self.engine.registry.items.all():
            with self.subTest(item=item.id):
                lab = icon_lab.compose(icon_lab.RenderRequest(layout="single", items=[{"item": item.id}]))
                self.assertEqual(lab["dots"], self.game_icon(item.id, 30, 20))
                self.assertEqual(lab["slots"][0]["name"], item.label)

    def test_item_grid_equals_icon_renderer(self):
        ids = [item.id for item in self.engine.registry.items.all()][:12]
        lab = icon_lab.compose(icon_lab.RenderRequest(layout="grid", items=[{"item": i} for i in ids]))
        self.engine.dotpad.clear()
        for obj, item_id in zip(IconGrid().place([{"id": i} for i in ids]), ids):
            self.engine.icons.draw({**obj, "type": "resource", "id": f"inventory_{item_id}"})
        self.assertEqual(lab["dots"], self.engine.dotpad.to_list())

    def test_unknown_item_is_refused(self):
        from fastapi import HTTPException
        with self.assertRaises(HTTPException):
            icon_lab.compose(icon_lab.RenderRequest(items=[{"item": "no_such_item"}]))

    def stock_everything_and_open_inventory(self):
        e = self.engine
        for item in e.registry.items.all():
            if item.store.get(e) < 1:
                item.store.add(e, 1)
        e.set_page("inventory")
        return e.registry.features["inventory"]

    def test_inventory_layout_renders_every_page_of_every_tab_as_the_game_does(self):
        from game.inventory.feature import TABS
        e = self.engine
        inventory = self.stock_everything_and_open_inventory()
        pages = inventory.pages()
        self.assertEqual({tab for tab, _ in pages}, set(TABS), "every tab has items when everything is stocked")
        shown = []
        for index in range(len(pages)):
            with self.subTest(page=index):
                lab = icon_lab.compose(icon_lab.RenderRequest(layout="inventory", page=index))
                e.inventory_page = index
                e.render()
                self.assertEqual(lab["dots"], e.dotpad.to_list(), f"page {index + 1}, pin for pin")
                self.assertEqual((lab["page"], lab["pages"]), (index, len(pages)))
                state = inventory.public()
                self.assertEqual((lab["tab"], lab["tab_label"], lab["tab_page"], lab["tab_pages"]),
                                 (state["tab"], state["tab_label"], state["tab_page"], state["tab_pages"]))
                # The tab row the game draws: every TABS entry, the current one selected.
                game_tabs = [(o["tab"], o["label"], o["selected"]) for o in e.get_objects() if o.get("type") == "inventory_tab"]
                self.assertEqual([(s["tab"], s["name"], s["selected"]) for s in lab["slots"] if "tab" in s], game_tabs)
                self.assertEqual([t for t, _, _ in game_tabs], list(TABS))
                self.assertEqual([t["tab"] for t in lab["tabs"]], list(TABS))
                self.assertEqual(lab["problems"], [])
                shown += [slot["item"] for slot in lab["slots"] if "item" in slot]
        self.assertEqual(sorted(shown), sorted(item.id for item in e.registry.items.all()))

    def test_inventory_tab_choice_opens_the_tab_as_the_game_does(self):
        from game.inventory.feature import TABS
        e = self.engine
        inventory = self.stock_everything_and_open_inventory()
        for tab in TABS:
            with self.subTest(tab=tab):
                lab = icon_lab.compose(icon_lab.RenderRequest(layout="inventory", page=0, tab=tab))
                e.inventory_page = 0
                inventory.open_tab(str(tab), {})
                e.render()
                self.assertEqual(lab["dots"], e.dotpad.to_list())
                self.assertEqual((lab["page"], lab["tab"], lab["tab_page"]), (e.inventory_page, tab, 1))
        with self.assertRaises(ValidationError):
            icon_lab.RenderRequest(layout="inventory", tab=max(TABS) + 1)

if __name__ == "__main__":
    unittest.main()
