"""Inventory tabs (user test 2): four tabs in the grid's top row; below them six items in 2 x 3 larger
frames (user test 3 version "grid-2x3")."""
import tempfile
import unittest

from engine.config import load_config
from engine.core.engine import GameEngine
from game.inventory.feature import ITEM_HEIGHT, ITEM_WIDTH, POSITIONS, TABS


class InventoryTabTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.e = GameEngine(load_config('game'), save_dir=folder.name)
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
            self.assertEqual(selected['tts'], f"{selected['label']} tab, selected.")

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
                self.assertTrue(reply['tts'].startswith(label + '.'))

    def test_pages_turn_across_tabs_and_name_the_new_tab(self):
        e = self.e
        seen = []
        e.inventory_page = 0
        for _ in range(e.inventory_page_count - 1):
            before = self.tab_of_page()
            reply = e.perform_action('inventory_page:1', {})
            if self.tab_of_page() != before:
                self.assertTrue(reply['tts'].startswith(TABS[self.tab_of_page()][0] + '.'))
            else:
                self.assertEqual(reply['tts'], 'Next page')
            seen.append(self.tab_of_page())
        self.assertEqual(sorted(set(seen) | {1}), [1, 2, 3, 4])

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

    def test_selected_tab_is_open_below_the_others_closed_and_apart(self):
        e = self.e
        for tab in TABS:
            e.perform_action(f'inventory_tab:{tab}', {})
            e.render()
            m = e.dotpad.matrix
            for t in self.tabs():
                left, right, bottom = t['x'] - 6, t['x'] + 6, t['y'] + 5
                inner = [m[bottom][x] for x in range(left + 1, right)]
                with self.subTest(tab=tab, drawn=t['tab']):
                    self.assertEqual(set(inner), {0} if t['selected'] else {1})
                    self.assertEqual(m[bottom][left], 1)
                    self.assertEqual(m[bottom][right], 1)
            for x in (14, 15, 29, 30, 44, 45):          # two lowered pins between tabs
                self.assertEqual([m[y][x] for y in range(0, 13)], [0] * 13)

    def test_six_items_per_page_in_2x3_frames_apart_from_each_other_and_the_tabs(self):
        e = self.e
        self.assertEqual(len(POSITIONS), 6)
        self.assertEqual((ITEM_WIDTH, ITEM_HEIGHT), (19, 13))
        e.inventory_items_per_page = 12                  # the config value cannot raise it above six
        shown = []
        for page in range(e.inventory_page_count):
            e.inventory_page = page
            e.render()
            items = [o for o in e.get_objects() if o['type'] == 'resource']
            shown += [o['id'] for o in items]
            with self.subTest(page=page):
                self.assertLessEqual(len(items), 6)
                self.assertEqual([(o['x'], o['y']) for o in items], POSITIONS[:len(items)])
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

    def test_state_reports_do_not_change_the_saved_page_fields(self):
        e = self.e
        e.return_to_scene()                        # e.g. a loaded game at home: only drawing the page sets them
        e.inventory_page_count = 1
        e.get_state()
        self.assertEqual(e.inventory_page_count, 1)


if __name__ == '__main__':
    unittest.main()
