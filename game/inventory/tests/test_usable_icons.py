import tempfile
import unittest

from engine.config import load_config
from engine.core.engine import GameEngine
from engine.items import SymbolSet
from game.inventory.feature import USABLE_SYMBOL


class UsableIconsTests(unittest.TestCase):
    def test_all_selectable_items_use_one_check_mark_in_each_symbol_set(self):
        for symbol_set in SymbolSet:
            with tempfile.TemporaryDirectory() as tmp:
                config = load_config('game')
                config['interaction']['inventory']['symbol_set'] = str(symbol_set)
                e = GameEngine(config, save_dir=tmp)
                for item in e.registry.items.all():
                    item.store.add(e, 20)
                e.open_inventory()
                seen = set()
                for page in range(e.inventory_page_count):
                    e.inventory_page = page
                    for obj in e.get_objects():
                        if obj['type'] != 'resource':
                            continue
                        item = e.registry.items.get(obj['id'].removeprefix('inventory_'))
                        pattern = e.icons.spec(obj).pattern
                        if item.select:
                            self.assertEqual(pattern, USABLE_SYMBOL)
                            self.assertIn('Usable item', obj['tts'])
                            self.assertEqual(obj['action'], item.select)
                            seen.add(item.id)
                        else:
                            self.assertNotEqual(pattern, USABLE_SYMBOL)
                self.assertTrue({'gold_pickaxe', 'gold_rod', 'food_grilled_fish'} <= seen)
                # The same resource renderer on other screens must keep its normal drawing.
                e.set_page('home')
                self.assertEqual(e.registry.features['inventory'].icon_rows({'id': 'inventory_gold_pickaxe'}), ())
