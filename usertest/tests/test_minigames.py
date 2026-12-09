"""Run with: python -m unittest discover -s tactile-compare/tests"""
import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'usertest2'))
from minigames import MinigameSession, SCENARIOS
from game.pasture.feature import Pasture, wool_texture


class MinigameTests(unittest.TestCase):
    def setUp(self):
        self.session = MinigameSession()
        self.addCleanup(self.session.stop)

    def test_all_scenarios_start_and_restart_without_progress(self):
        for key in SCENARIOS:
            with self.subTest(key=key):
                reply = self.session.start(key)
                self.assertFalse(reply['done'])
                self.assertEqual(reply['state']['page'], reply['start_page'])
                self.assertNotIn('spectator', reply['state'])
                self.assertFalse(self.session.tick()['done'])

    def test_success_is_frozen_and_main_game_never_returned(self):
        for key in SCENARIOS:
            with self.subTest(key=key):
                first = self.session.start(key)
                e = self.session.engine
                if key in ('water', 'fertilizer'):
                    e.farm_plots['plot_1']['watered' if key == 'water' else 'fertilized'] = True
                elif key in ('egg', 'shearing'):
                    e.pasture_goods['egg' if key == 'egg' else 'wool'] += 1
                else:
                    resource = {'harvest': 'crops', 'cooking': 'foods', 'fishing': 'fish'}.get(key)
                    if resource:
                        e.resources[resource]['test_reward'] = 1
                    else:
                        e.resources['stone'] += 1
                e.set_page('home')
                reply = self.session.tick()
                self.assertTrue(reply['done'])
                self.assertEqual(reply['outcome'], 'clear')
                self.assertEqual(reply['state'], first['state'])
                with patch.object(e, 'pointer_down', side_effect=AssertionError('post-completion input')), \
                     patch.object(e, 'visual_tick', side_effect=AssertionError('post-completion tick')):
                    self.assertEqual(self.session.pointer('down', 30, 20), reply)
                    self.assertEqual(self.session.tick(), reply)

    def test_cancel_does_not_count_as_clear(self):
        first = self.session.start('shearing')
        e = self.session.engine
        reply = self.session._reply(e.perform_action('animal:cancel', {}))
        self.assertTrue(reply['done'])
        self.assertEqual(reply['outcome'], 'fail')
        self.assertEqual(reply['state']['page'], first['start_page'])

    def test_real_shearing_sweep_clears_once_and_restarts(self):
        first = self.session.start('shearing')
        reply = first
        for y in range(1, 36, 2):
            xs = range(2, 57, 2) if y % 4 == 1 else range(56, 1, -2)
            for x in xs:
                reply = self.session.pointer('move', x, y)
                if reply['done']:
                    break
            if reply['done']:
                break
        self.assertTrue(reply['done'])
        self.assertEqual(reply['outcome'], 'clear')
        goods = copy.deepcopy(self.session.engine.pasture_goods)
        for kind in ('move', 'down', 'drag', 'up'):
            self.session.pointer(kind, 30, 20)
        self.assertEqual(self.session.engine.pasture_goods, goods)
        restarted = self.session.start('shearing')
        self.assertFalse(restarted['done'])
        self.assertEqual(restarted['state']['dots'], first['state']['dots'])

    def test_wool_surface_pin_count_halved_without_changing_sweep_area(self):
        first = self.session.start('shearing')
        targets = Pasture.wool_dots()
        textured = [(x, y) for x, y in targets if wool_texture(x, y)]
        self.assertTrue(.48 < len(textured) / len(targets) < .52)
        self.assertEqual(sum(first['state']['dots'][y][x] for x, y in targets), len(textured))


if __name__ == '__main__':
    unittest.main()
