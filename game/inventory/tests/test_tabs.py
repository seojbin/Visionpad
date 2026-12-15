"""Inventory tabs: four browser-style tabs in a strip across the top of the pad (rows 0-8), the items below
them in the chosen grid layout (GRIDS): eight in 2 x 4 13 x 13 frames (default) or six in 2 x 3 larger
frames (user test 3 version "grid-2x3").
Every tab test runs in both layouts."""
import tempfile
import unittest

from engine.config import load_config
from engine.core.engine import GameEngine
from game.inventory.feature import GRIDS, TABS, TAB_ANNOUNCEMENTS


def engine_with_grid(grid, save_dir):
    """The single frame style, whose frames these tests measure (the styles: test_frame_styles.py)."""
    config = load_config('game')
    config['interaction']['inventory']['grid'] = grid
    config['interaction']['inventory']['frame_style'] = 'single'
    return GameEngine(config, save_dir=save_dir)


class InventoryTabTests:
    """Tabs, selection and paging across tabs; run once per layout by the classes below."""
    GRID = None

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.e = engine_with_grid(self.GRID, folder.name)
        self.assertEqual(self.e.inventory_grid, self.GRID)
        for item in self.e.registry.items.all():
            item.store.add(self.e, 20)
        self.e.open_inventory()

    def tabs(self):
        return [o for o in self.e.get_objects() if o['type'] == 'inventory_tab']

    def tab_of_page(self):
        return self.e.get_state()['inventory']['tab']

    def test_four_tabs_on_every_page_one_selected(self):
        e = self.e
        self.assertEqual([t['label'] for t in self.tabs()], ['Food', 'Seeds and crops', 'Fish and minerals', 'Tools'])
        for page in range(e.inventory_page_count):
            e.inventory_page = page
            tabs = self.tabs()
            self.assertEqual([t['tab'] for t in tabs if t['selected']], [self.tab_of_page()])
            selected = next(t for t in tabs if t['selected'])
            suffix = 'page' if selected['pages'] == 1 else 'pages'
            self.assertEqual(selected['tts'], f"{selected['label']} tab, selected, {selected['pages']} {suffix}.")

    def test_gold_opens_the_food_tab(self):
        items = [o['id'] for o in self.e.get_objects() if o['type'] == 'resource']
        self.assertEqual(items[0], 'inventory_coin')
        self.assertTrue(all(i.startswith('inventory_food_') for i in items[1:]))

    def test_selecting_a_tab_opens_its_first_page(self):
        e = self.e
        for tab, (label, _) in TABS.items():
            with self.subTest(tab=label):
                reply = e.perform_action(f'inventory_tab:{tab}', {})
                self.assertEqual(self.tab_of_page(), tab)
                self.assertEqual(e.get_state()['inventory']['tab_page'], 1)
                self.assertEqual(reply['tts'], TAB_ANNOUNCEMENTS[tab] if tab != 1 else 'Food. Page 1 of ' + str(e.get_state()['inventory']['tab_pages']) + '.')

    def test_pages_cross_tabs_with_one_word_and_panel_counts_only_current_tab(self):
        e = self.e
        inv = e.registry.features['inventory']
        for tab in TABS:
            e.perform_action(f'inventory_tab:{tab}', {})
            count = inv.public()['tab_pages']
            self.assertEqual(inv.panel(), (0, count, None))
            self.assertEqual(e.lower_panel_state()['pages'], count)
            for n in range(count - 1):
                reply = e.perform_action('inventory_page:1', {})
                self.assertEqual(reply['tts'], 'Next page')
                self.assertEqual(inv.panel(), (n + 1, count, None))
                self.assertEqual(self.tab_of_page(), tab)
            if tab != 4:
                reply = e.perform_action('inventory_page:1', {})
                self.assertEqual(self.tab_of_page(), tab + 1)
                self.assertEqual(reply['tts'], TAB_ANNOUNCEMENTS[tab + 1])
                self.assertEqual(inv.panel()[0], 0)
                reply = e.perform_action('inventory_page:-1', {})
                self.assertEqual(self.tab_of_page(), tab)
                self.assertEqual(reply['tts'], TAB_ANNOUNCEMENTS[tab])

    def test_an_empty_tab_stays_and_says_so(self):
        e = self.e
        for item in e.registry.items.all():
            if item.category in ('seed', 'crop'):
                item.store.add(e, -item.store.get(e))
        e.inventory_page = 0
        reply = e.perform_action('inventory_tab:2', {})
        self.assertEqual(reply['tts'], 'Seeds and crops. No items.')
        self.assertEqual(self.tab_of_page(), 1)
        tab = next(t for t in self.tabs() if t['tab'] == 2)
        self.assertEqual(tab['tts'], 'Seeds and crops tab, empty.')

    def test_tabs_sit_in_the_strip_at_the_top(self):
        tabs = self.tabs()
        self.assertEqual([(t['x'], t['y']) for t in tabs], [(7, 3), (22, 3), (37, 3), (52, 3)])
        for t in tabs:
            self.assertEqual((t['width'], t['height'], t['hit_width'], t['hit_height']), (13, 7, 13, 9))
            self.assertTrue(t['skip_grid'])
        self.assertEqual([(t['grid_row'], t['grid_column'], t['grid_slot']) for t in tabs],
                         [(0, c, c) for c in range(4)])   # the companion window's top row of cards

    def test_selected_tab_is_open_on_the_line_the_others_are_symbols_alone(self):
        """Browser-style tabs: one line across the pad on row 8, open under the selected tab, whose two
        sides (x = centre +- 6) run over rows 0-8 with no top line; the other tabs have no sides or top."""
        e = self.e
        for tab in TABS:
            e.perform_action(f'inventory_tab:{tab}', {})
            e.render()
            m = e.dotpad.matrix
            selected = next(t for t in self.tabs() if t['selected'])
            left, right = selected['x'] - 6, selected['x'] + 6
            with self.subTest(tab=tab):
                self.assertEqual(selected['tab'], tab)
                self.assertEqual([m[8][x] for x in range(60)],
                                 [0 if left < x < right else 1 for x in range(60)])   # open under the tab only
                for x in (left, right):
                    self.assertEqual([m[y][x] for y in range(0, 9)], [1] * 9)         # its sides, rows 0-8
                self.assertEqual([m[0][left + 1], m[0][right - 1]], [0, 0])               # no top line
                for y in (9, 10):                        # two lowered rows under the line
                    self.assertEqual(m[y], [0] * 60)
            for t in self.tabs():
                if t['selected']:
                    continue
                with self.subTest(tab=tab, drawn=t['tab']):
                    for x in (t['x'] - 6, t['x'] + 6):   # no sides
                        self.assertEqual([m[y][x] for y in range(0, 8)], [0] * 8)
                    self.assertEqual([m[0][x] for x in (t['x'] - 6, t['x'] + 6)], [0, 0])
            for x in (14, 15, 29, 30, 44, 45):          # nothing between tabs above the line
                self.assertEqual([m[y][x] for y in range(0, 9)], [0] * 8 + [1])

    def test_pages_hold_the_layouts_items_and_turn_through_every_item_once(self):
        e = self.e
        e.inventory_items_per_page = 12                  # the config value cannot raise it above the layout's
        per_page = GRIDS[self.GRID].per_page
        shown, sizes = [], []
        for page in range(e.inventory_page_count):
            e.inventory_page = page
            items = [o['id'] for o in e.get_objects() if o['type'] == 'resource']
            shown += items
            sizes.append(len(items))
        self.assertEqual(max(sizes), per_page)
        self.assertEqual(len(shown), len(set(shown)))
        owned = sum(1 for item in e.registry.items.all() if item.store.get(e) > 0)
        self.assertEqual(len(shown), owned)

    def test_items_per_page_setting_still_lowers_the_page_size(self):
        e = self.e
        e.inventory_items_per_page = 4
        e.inventory_page = 0
        self.assertEqual(len([o for o in e.get_objects() if o['type'] == 'resource']), 4)

    def test_state_reports_do_not_change_the_saved_page_fields(self):
        e = self.e
        e.return_to_scene()                        # e.g. a loaded game at home: only drawing the page sets them
        e.inventory_page_count = 1
        e.get_state()
        self.assertEqual(e.inventory_page_count, 1)


class InventoryTabTests2x4(InventoryTabTests, unittest.TestCase):
    """The default layout: eight items in two rows of four 13 x 13 frames under the tab strip."""
    GRID = '2x4'

    def test_eight_items_per_page_in_13_by_13_frames_under_the_strip(self):
        e = self.e
        grid = GRIDS['2x4']
        positions = list(grid.positions)
        self.assertEqual(grid.per_page, 8)
        self.assertEqual(positions, [(7, 17), (22, 17), (37, 17), (52, 17), (7, 32), (22, 32), (37, 32), (52, 32)])
        for page in range(e.inventory_page_count):
            e.inventory_page = page
            e.render()
            items = [o for o in e.get_objects() if o['type'] == 'resource']
            with self.subTest(page=page):
                self.assertLessEqual(len(items), 8)
                self.assertEqual([(o['x'], o['y']) for o in items], positions[:len(items)])
                self.assertEqual([(o['grid_row'], o['grid_column'], o['grid_slot']) for o in items],
                                 [(1 + i // 4, i % 4, 4 + i) for i in range(len(items))])
                for o in items:                          # double-framed items too
                    self.assertTrue(o['skip_grid'])
                    self.assertEqual((o['width'], o['height'], o['hit_width'], o['hit_height']), (13, 13, 13, 13))
                m = e.dotpad.matrix
                for o in items:                          # the frame's corners: rows 11-23 and 26-38
                    for x, y in ((o['x'] - 6, o['y'] - 6), (o['x'] + 6, o['y'] + 6)):
                        self.assertEqual(m[y][x], 1)
                for y in (24, 25, 39):                   # between the rows, under the last row
                    self.assertEqual(m[y], [0] * 60)
        self.assertEqual(e.inventory_page_count, 9)


class InventoryTabTests2x3(InventoryTabTests, unittest.TestCase):
    GRID = '2x3'

    def test_six_items_per_page_in_2x3_frames_apart_from_each_other_and_the_tabs(self):
        e = self.e
        grid = GRIDS['2x3']
        positions = list(grid.positions)
        self.assertEqual(grid.per_page, 6)
        self.assertEqual((grid.width, grid.height), (19, 13))
        e.inventory_items_per_page = 12                  # the config value cannot raise it above six
        shown = []
        for page in range(e.inventory_page_count):
            e.inventory_page = page
            e.render()
            items = [o for o in e.get_objects() if o['type'] == 'resource']
            shown += [o['id'] for o in items]
            with self.subTest(page=page):
                self.assertLessEqual(len(items), 6)
                self.assertEqual([(o['x'], o['y']) for o in items], positions[:len(items)])
                self.assertEqual([(o['grid_row'], o['grid_column']) for o in items],
                                 [(1 + i // 3, i % 3) for i in range(len(items))])
                for o in items:
                    self.assertEqual((o['width'], o['height'], o['hit_width'], o['hit_height']), (19, 13, 17, 11))
                m = e.dotpad.matrix
                if len(items) == 6:
                    for o in items:                      # the frame's corners: x-9..x+9, y-6..y+6
                        for x, y in ((o['x'] - 9, o['y'] - 6), (o['x'] + 9, o['y'] + 6)):
                            self.assertEqual(m[y][x], 1)
                for x in (19, 39):                       # one lowered pin between columns
                    self.assertEqual([m[y][x] for y in range(13, 40)], [0] * 27)
                for y in (12, 26):                       # under the tabs, between the rows
                    self.assertEqual(m[y], [0] * 60)
        self.assertEqual(len(shown), len(set(shown)))
        self.assertGreater(e.inventory_page_count, 9)    # more pages than with eight per page


if __name__ == '__main__':
    unittest.main()
