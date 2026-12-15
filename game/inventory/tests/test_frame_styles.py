"""Inventory frame styles (engine/items FrameStyle, engine/display/icons.py FRAME_STYLES), chosen by
engine/config/game.json interaction.inventory.frame_style: the setting, that it changes only the
inventory's item area, the inner boxes, the lines between cells, the double_side_out exemption, and
double_side against user test 2's narrow icon frame."""
import json
import random
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from engine.config import load_config
from engine.core.engine import GameEngine
from engine.display import icons
from engine.display.icons import FRAME_STYLES, FrameStyleDrawing, ItemArea, inner_box, symbol_rows
from engine.items import Frame, FrameStyle, SymbolSet, style_of
from engine.tools import tactile_audit
from game.inventory.feature import GRIDS, check_frame_fit

ROOT = Path(__file__).resolve().parents[3]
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
FRAMELESS = (FrameStyle.NONE, FrameStyle.LATTICE, FrameStyle.CROSS, FrameStyle.CROSS_MID)


def refused(grid, frame_style, symbol_set):
    try:
        check_frame_fit(grid, frame_style, symbol_set)
    except ValueError:
        return True
    return False


def symbol_set_for(grid, frame_style):
    """big, or narrow where big is refused (double_side in 2x4)."""
    return SymbolSet.NARROW if refused(grid, frame_style, SymbolSet.BIG) else SymbolSet.BIG


def engine(tmp, grid="2x4", frame_style=None, symbol_set=None):
    return GameEngine(tactile_audit.game_config(symbol_set, grid, frame_style), save_dir=tmp)


def owned_pages(e):
    """Render every inventory page with every item owned; yields (dots, item entries) per page."""
    for item in e.registry.items.all():
        item.store.add(e, 1)
    e.set_page("inventory")
    e.get_inventory_objects()
    for page in range(e.inventory_page_count):
        e.inventory_page = page
        e.render()
        objects = e.get_objects()
        yield e.dotpad.to_list(), [o for o in objects if o.get("type") == "resource"]


def box_pins(left, top, right, bottom):
    return {(x, y) for x in range(left, right + 1) for y in (top, bottom)} | \
           {(x, y) for y in range(top, bottom + 1) for x in (left, right)}


def raised(dots, left, top, right, bottom):
    return {(x, y) for y in range(top, bottom + 1) for x in range(left, right + 1) if dots[y][x]}


def symbol_pins(e, obj):
    rows = e.icons.spec(obj).pattern or e.icons.PATTERNS.get(e.icons.spec(obj).symbol, ())
    if not rows:
        return set()
    width, height = max(map(len, rows)), len(rows)
    return {(obj["x"] + c - width // 2, obj["y"] + r - height // 2)
            for r, row in enumerate(rows) for c, v in enumerate(row) if v == "1"}


class FrameStyleSettingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def test_the_default_is_lattice_and_every_style_has_a_drawing(self):
        self.assertEqual(load_config("game")["interaction"]["inventory"]["frame_style"], "lattice")
        self.assertEqual(set(FRAME_STYLES), set(FrameStyle))
        self.assertEqual([str(s) for s in FrameStyle], ["single", "double_side", "double_side_out", "none",
                                                        "lattice", "cross", "cross_mid"])
        config = load_config("game")
        del config["interaction"]["inventory"]["frame_style"]
        e = GameEngine(config, save_dir=self.temp.name)               # missing: the default
        self.assertEqual(e.inventory_frame_style, FrameStyle.LATTICE)

    def test_an_unknown_style_name_stops_the_game_at_load(self):
        for name in ("double", "Single", "", None):
            with self.subTest(name=name):
                config = load_config("game")
                config["interaction"]["inventory"]["frame_style"] = name
                with self.assertRaisesRegex(ValueError, r"interaction\.inventory\.frame_style.*unknown frame style.*"
                                            r"'single', 'double_side', 'double_side_out', 'none', 'lattice', "
                                            r"'cross', 'cross_mid'"):
                    GameEngine(config, save_dir=self.temp.name)

    def test_every_style_loads_and_is_not_saved(self):
        for style in FrameStyle:
            with self.subTest(style=style):
                e = engine(self.temp.name, "2x3", style)
                self.assertEqual(e.inventory_frame_style, style)
                self.assertNotIn("inventory_frame_style", e.registry.owners)
                snapshot = e.snapshot()
                self.assertNotIn("inventory_frame_style", snapshot)
                if style != FrameStyle.SINGLE:
                    self.assertNotIn(str(style), repr(snapshot))

    def test_double_side_with_big_symbols_in_2x4_is_refused_at_load(self):
        """The big crop and fish are 9 pins wide; inward doubled sides leave 7 with a lowered pin each side."""
        with self.assertRaisesRegex(ValueError, r"interaction\.inventory\.frame_style: 'double_side'.*2x4.*'big'.*"
                                    r"crop \(9 pins\), fish \(9 pins\).*symbol_set 'narrow' or 'small' or grid '2x3'"):
            engine(self.temp.name, "2x4", FrameStyle.DOUBLE_SIDE, SymbolSet.BIG)
        combinations = [(g, f, s) for g in GRIDS for f in FrameStyle for s in SymbolSet]
        self.assertEqual(len(combinations), 42)
        self.assertEqual([c for c in combinations if refused(*c)], [("2x4", FrameStyle.DOUBLE_SIDE, SymbolSet.BIG)])
        engine(self.temp.name, "2x4", FrameStyle.DOUBLE_SIDE, SymbolSet.NARROW)
        engine(self.temp.name, "2x3", FrameStyle.DOUBLE_SIDE, SymbolSet.BIG)


class ItemAreaTests(unittest.TestCase):
    def test_gaps_lines_and_crosses_come_from_each_grid(self):
        wide, narrow = GRIDS["2x4"].area(), GRIDS["2x3"].area()
        self.assertEqual(wide.gap_columns, ((14, 15), (29, 30), (44, 45)))
        self.assertEqual(wide.gap_rows, ((24, 25),))
        self.assertEqual(narrow.gap_columns, ((19, 19), (39, 39)))
        self.assertEqual(narrow.gap_rows, ((26, 26),))
        self.assertEqual(wide.cross_points, ((14, 24), (29, 24), (44, 24)))
        self.assertEqual(narrow.cross_points, ((19, 26), (39, 26)))
        self.assertTrue(wide.outward_fits)
        self.assertFalse(narrow.outward_fits)          # 2x3 frames start at x 0
        self.assertEqual(wide.bounds, (1, 11, 58, 38))
        self.assertEqual(wide.keep_clear, ((0, 0, 59, 8),))   # the tab strip
        self.assertEqual(narrow.keep_clear, ((0, 0, 59, 8),))
        self.assertEqual(narrow.bounds, (0, 13, 58, 39))

    def test_cross_mid_arm_is_the_longest_that_keeps_clear(self):
        for grid in GRIDS:
            with self.subTest(grid=grid):
                area = GRIDS[grid].area()
                arm = area.cross_arm()
                self.assertGreater(arm, 2)                 # longer than cross's
                self.assertLessEqual(arm, 5)
                if arm < 5:
                    self.assertLess(area.cross_arm(arm + 1), arm + 1)
        self.assertEqual({g: GRIDS[g].area().cross_arm() for g in GRIDS}, {"2x4": 5, "2x3": 5})
        # A tab or symbol in the way shortens the arm.
        area = GRIDS["2x3"].area()
        blocked = ItemArea(area.cells, keep_clear=area.keep_clear + ((19, 21, 19, 21),))   # 5 above the cross
        self.assertEqual(blocked.cross_arm(), 3)


class ChangesOnlyTheItemAreaTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def render_all(self, grid, frame_style, symbol_set):
        """Pins and objects of every tactile_audit scenario, with fixed random draws and clock."""
        clock = [1000.0]

        def tick():
            clock[0] += 0.001
            return clock[0]
        result = {}
        with mock.patch.object(time, "monotonic", tick), mock.patch.object(time, "time", tick):
            for name, setup in tactile_audit.all_scenarios(grid):
                random.seed(1)
                clock[0] = 1000.0
                e = engine(self.temp.name, grid, frame_style, symbol_set)
                random.seed(2)
                try:
                    setup(e)
                except tactile_audit.PageMissing:
                    continue
                e.render()
                result[name] = (e.current_page, e.dotpad.to_list(), e.timepad.to_list(), e.get_objects())
        return result

    def test_each_style_changes_only_inventory_item_area_pins(self):
        for grid in GRIDS:
            area = GRIDS[grid].area()
            left, top, right, bottom = area.bounds
            for style in FrameStyle:
                if style == FrameStyle.SINGLE:
                    continue
                symbol_set = symbol_set_for(grid, style)
                single = self.render_all(grid, FrameStyle.SINGLE, symbol_set)
                other = self.render_all(grid, style, symbol_set)
                self.assertEqual(set(other), set(single))
                self.assertIn("page flower_seeds", single)
                changed = set()
                for name, (page, dots, timepad, objects) in single.items():
                    _, other_dots, other_timepad, other_objects = other[name]
                    with self.subTest(grid=grid, style=style, scenario=name):
                        self.assertEqual(other_objects, objects)
                        self.assertEqual(other_timepad, timepad)
                        if other_dots == dots:
                            continue
                        changed.add(name)
                        self.assertEqual(page, "inventory")
                        tabs = [tactile_audit.tactile.object_box(o) for o in objects
                                if o.get("type") == "inventory_tab"]
                        for y, row in enumerate(dots):
                            for x, value in enumerate(row):
                                if value != other_dots[y][x]:
                                    self.assertTrue(left - 1 <= x <= right + 1 and top <= y <= bottom, (x, y))
                                    self.assertFalse(any(l <= x <= r and t <= y <= b for l, t, r, b in tabs), (x, y))
                inventory = {name for name, (page, *_rest) in single.items() if page == "inventory"}
                with self.subTest(grid=grid, style=style):
                    self.assertGreaterEqual(len(inventory), 8)
                    self.assertEqual(changed, inventory)


class FramesAndInnerBoxesTests(unittest.TestCase):
    """Every item entry on every page, every grid and style (big symbols, narrow where big is refused)."""
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def check_pages(self, grid, style, check):
        e = engine(self.temp.name, grid, style, symbol_set_for(grid, style))
        items = e.registry.items
        seen = 0
        for dots, entries in owned_pages(e):
            for obj in entries:
                item = items.get(obj["id"].removeprefix("inventory_"))
                frame, symbol = style_of(item)
                x, y, x0, y0, x1, y1 = icons._box(obj)
                with self.subTest(grid=grid, style=style, item=item.id):
                    check(e, dots, obj, frame, symbol, (x0, y0, x1, y1))
                seen += 1
        self.assertGreaterEqual(seen, 50)

    def test_frameless_styles_show_the_symbol_or_the_inner_box_alone(self):
        def check(e, dots, obj, frame, symbol, box):
            inside = raised(dots, *box)
            if frame == Frame.DOUBLE or not symbol:
                self.assertEqual(inside, box_pins(*inner_box(*box)) | symbol_pins(e, obj))
            else:
                self.assertEqual(inside, symbol_pins(e, obj))
        for grid in GRIDS:
            for style in FRAMELESS:
                self.check_pages(grid, style, check)

    def test_double_sides_keep_the_inner_box_inside_the_frame(self):
        def check_for(style):
            def check(e, dots, obj, frame, symbol, box):
                x0, y0, x1, y1 = box
                area = GRIDS[e.inventory_grid].area()
                lines = FRAME_STYLES[style].side_lines(x0, x1, area)
                frame_pins = {(x, y) for x in range(x0, x1 + 1) for y in (y0, y1)} | \
                             {(x, y) for x in lines for y in range(y0, y1 + 1)}
                for px, py in frame_pins:
                    self.assertTrue(dots[py][px], (px, py))
                inner = max(v for v in lines if v < obj["x"]) + 1, min(v for v in lines if v > obj["x"]) - 1
                inside = raised(dots, inner[0], y0 + 1, inner[1], y1 - 1)
                expected = symbol_pins(e, obj)
                if frame == Frame.DOUBLE:
                    inset = 3 if style == FrameStyle.DOUBLE_SIDE or not area.outward_fits else 2
                    ibox = inner_box(x0, y0, x1, y1, inset)
                    self.assertGreaterEqual(ibox[0] - inner[0], 1)     # a lowered pin from the sides
                    self.assertGreaterEqual(inner[1] - ibox[2], 1)
                    expected |= box_pins(*ibox)
                self.assertEqual(inside, expected)
            return check
        for grid in GRIDS:
            for style in (FrameStyle.DOUBLE_SIDE, FrameStyle.DOUBLE_SIDE_OUT):
                self.check_pages(grid, style, check_for(style))

    def test_double_side_out_joins_neighbours_and_turns_inward_at_the_screen_edge(self):
        for grid, lines in (("2x4", {13, 14, 15, 16, 0, 1, 58, 59}), ("2x3", {0, 1, 57, 58, 18, 19, 20})):
            e = engine(self.temp.name, grid, FrameStyle.DOUBLE_SIDE_OUT)
            dots, entries = next(owned_pages(e))
            y = entries[0]["y"]
            with self.subTest(grid=grid):
                self.assertTrue(all(dots[y][x] for x in lines), [x for x in lines if not dots[y][x]])
        # 2x3: the outer edges go inward, x 59 stays lowered.
        self.assertFalse(dots[y][59])

    def test_lattice_and_crosses_draw_only_between_cells(self):
        for grid in GRIDS:
            area = GRIDS[grid].area()
            left, top, right, bottom = area.bounds
            arm = area.cross_arm()
            expected = {
                FrameStyle.NONE: set(),
                FrameStyle.LATTICE: {(x, y) for x in area.line_columns for y in range(top, bottom + 1)}
                | {(x, y) for y in area.line_rows for x in range(left, right + 1)},
                FrameStyle.CROSS: set().union(*(icons.cross_pins(x, y, 2) for x, y in area.cross_points)),
                FrameStyle.CROSS_MID: set().union(*(icons.cross_pins(x, y, arm) for x, y in area.cross_points)),
            }
            for style, pins in expected.items():
                e = engine(self.temp.name, grid, style)
                for dots, entries in owned_pages(e):
                    outside = {(x, y) for y in range(top, bottom + 1) for x in range(left, right + 1)
                               if dots[y][x] and not any(c[0] <= x <= c[2] and c[1] <= y <= c[3] for c in area.cells)}
                    with self.subTest(grid=grid, style=style):
                        self.assertEqual(outside, pins)


class DoubleSideOutExemptionTests(unittest.TestCase):
    """double_side_out breaks "framed icons stand alone" on purpose (tactile_audit JOINED_FRAME_STYLES);
    the exemption covers only its item frames."""
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def page(self, grid, style=FrameStyle.DOUBLE_SIDE_OUT):
        e = engine(self.temp.name, grid, style)
        for item in e.registry.items.all():
            item.store.add(e, 1)
        e.set_page("inventory")
        e.inventory_page = 1                          # a full page: every cell has a neighbour
        return e

    def test_the_same_frames_without_the_exemption_fail_the_rule(self):
        for grid in GRIDS:
            with self.subTest(grid=grid):
                e = self.page(grid)
                self.assertEqual(tactile_audit.check(e), [])
                objects = e.get_objects()
                joined = tactile_audit.joined_frames(e, objects)
                entries = {o["id"] for o in objects if o.get("type") == "resource"}
                self.assertEqual(joined, entries)
                self.assertFalse(any(i.startswith("inventory_tab") for i in joined))
                with mock.patch.object(tactile_audit, "JOINED_FRAME_STYLES", frozenset()):
                    problems = tactile_audit.check(e)
                self.assertTrue(problems)
                # Only the item frames: no symbol, inner box or tab is involved.
                for problem in problems:
                    self.assertNotIn("draw_icon_pattern", problem)
                    self.assertNotIn("inventory_tab", problem)
                    self.assertIn("inventory_", problem)

    def test_other_styles_get_no_exemption(self):
        for style in FrameStyle:
            if style in tactile_audit.JOINED_FRAME_STYLES:
                continue
            e = self.page("2x3", style)
            with self.subTest(style=style):
                self.assertEqual(tactile_audit.joined_frames(e, e.get_objects()), frozenset())
        self.assertEqual(tactile_audit.JOINED_FRAME_STYLES, {FrameStyle.DOUBLE_SIDE_OUT})

    def test_symbols_and_tabs_keep_their_rules(self):
        e = self.page("2x4")
        inventory = e.registry.features["inventory"]

        def touching(dotpad, obj, frame, rows, area):
            icons.item_double_side_out(dotpad, obj, frame, rows, area)
            _, _, x0, y0, x1, y1 = icons._box(obj)
            dotpad.draw_line(x0 + 1, y0, x0 + 1, y1)              # a line beside a 9-wide symbol

        def near_a_tab(dotpad, area):
            dotpad.set_dot(7, 9)                                  # touching the tab line (row 8)

        inventory.frame_style = FrameStyleDrawing(touching, near_a_tab)
        e.inventory_page = next(i for i, (tab, _) in enumerate(inventory.pages()) if tab == 3)   # fish: 9 wide
        problems = tactile_audit.check(e)
        self.assertTrue(any("draw_icon_pattern" in p and "touches object inventory_" in p for p in problems), problems)
        self.assertTrue(any("inventory_tab_3" in p for p in problems), problems)   # the selected tab draws the line
        self.assertFalse(any(f"inventory_tab_{t}" in p for p in problems for t in (1, 2, 4)), problems)


class DoubleSideMatchesUsertest2Tests(unittest.TestCase):
    def test_frame_pins_match_the_narrow_frame_on_the_same_slots(self):
        """User test 2's narrow icon frame (usertest/usertest2/data/test2.js) draws the 12 symbols in
        double_side frames 13x11; the 2x4 inventory's frames are 13x13, the same frame two rows taller:
        its top and bottom rows, and its doubled-side rows repeated in between. Frame pins only: the
        symbols there are at most 7x7, so everything outside each cell's central 7x7 is frame."""
        narrow, _, double_side = frozen_narrow()
        self.assertTrue(double_side)
        cell = narrow["cells"][0]
        side_row = cell[1]
        self.assertTrue(all(row == side_row for row in (cell[1], cell[-2])))     # the rows between are sides only
        stretched = [cell[0]] + [side_row] * 11 + [cell[-1]]
        with tempfile.TemporaryDirectory() as tmp:
            e = engine(tmp, "2x4", FrameStyle.DOUBLE_SIDE, SymbolSet.NARROW)
            for dots, entries in owned_pages(e):
                singles = [o for o in entries if e.icons.spec(o).frame == Frame.SINGLE]
                if len(singles) == len(entries) == 8:
                    break
            else:
                self.fail("no page of eight single-framed items")
        for obj in entries:
            x, y, x0, y0, x1, y1 = icons._box(obj)
            self.assertEqual((x1 - x0 + 1, y1 - y0 + 1), (13, 13))
            frame_area = [(px, py) for py in range(y0, y1 + 1) for px in range(x0, x1 + 1)
                          if not (abs(px - x) <= 3 and abs(py - y) <= 3)]
            with self.subTest(slot=(x, y)):
                self.assertEqual([bool(dots[py][px]) for px, py in frame_area],
                                 [stretched[py - y0][px - x0] == "1" for px, py in frame_area])


if __name__ == "__main__":
    unittest.main()
