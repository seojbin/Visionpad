"""Pasture and animal care layout: the pasture scene on the whole pad (no menu row) with the road from
the Farm exit, animal care with menu icons in the bottom row, no fence around the display; and animals
that calm down under the player's hand."""
import tempfile
import unittest
from unittest.mock import patch

from engine.config import load_config
from engine.core.engine import GameEngine
from engine.display.icons import DIVIDER_ROWS
from game.pasture.feature import HOME, ROAD_EAST, ROAD_WEST, STEPS

BOTTOM_ROW = range(29, 40)          # the icon grid's bottom slot boxes (y 29-39)


class SceneLayoutTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.e = GameEngine(load_config('game'), save_dir=self.tmp.name)
        self.e.resources['coin'] = 2000
        for kind in ('chicken', 'sheep'):
            self.e.buy_shop_item('animal', kind)
        self.e.travel_to('pasture')
        self.pasture = self.e.registry.features['pasture']

    def icons_in_bottom_row(self, object_type):
        icons = [o for o in self.e.get_objects() if o['type'] == object_type]
        self.assertEqual(len(icons), 2)
        for obj in icons:
            self.assertEqual((obj['width'], obj['height'], obj['hit_width'], obj['hit_height']), (13, 11, 11, 9))
            self.assertEqual(obj['y'] - obj['height'] // 2, BOTTOM_ROW[0])
            self.assertEqual(obj['y'] + obj['height'] // 2, BOTTOM_ROW[-1])

    def test_pasture_scene_fills_the_pad_with_animals_below_the_road_and_no_fence(self):
        e = self.e
        self.assertFalse([o for o in e.get_objects() if o['type'] == 'animal_icon'])   # no menu row
        road = (e.DOOR_ARROW_Y - 1, e.DOOR_ARROW_Y + 1)
        for ready in (False, True):
            for step in range(6):
                for breath in (0, -1):
                    for facing in (False, True):
                        with self.subTest(ready=ready, step=step, breath=breath, facing=facing):
                            for kind, animal in e.pasture_animals.items():
                                animal.update(ready=ready, step=step, facing_left=facing)
                                self.pasture.place(kind, animal)
                            self.pasture._breath_offset = breath
                            e.render()
                            m = e.dotpad.matrix
                            for y in DIVIDER_ROWS:                      # no divider
                                self.assertFalse(all(m[y]))
                            for y in range(0, 17):                      # above the animals: the road only
                                expected = [int(y in road and ROAD_WEST <= x <= ROAD_EAST) for x in range(55)]
                                self.assertEqual(m[y][:55], expected, y)
                                self.assertEqual(m[y][55:57], [0, 0])   # two lowered pins before the exit
        # No fence: nothing on the outer columns except the exit arrow on the right edge.
        door = range(e.DOOR_ARROW_Y - 2, e.DOOR_ARROW_Y + 3)
        for y in range(e.dotpad.height):
            self.assertEqual(e.dotpad.matrix[y][0:3], [0, 0, 0])
            if y not in door:
                self.assertEqual(e.dotpad.matrix[y][55:60], [0] * 5)

    def test_animal_care_figure_above_bottom_icons(self):
        e = self.e
        for kind in ('chicken', 'sheep'):
            for ready in (False, True):
                for breath in (0, -1):
                    with self.subTest(kind=kind, ready=ready, breath=breath):
                        e.perform_action('animal:open:' + kind, {})
                        e.pasture_animals[kind]['ready'] = ready
                        self.pasture._breath_offset = breath
                        self.icons_in_bottom_row('animal_care')
                        e.render()
                        m = e.dotpad.matrix
                        for y in range(27, BOTTOM_ROW[0]):              # two lowered rows above the icons
                            self.assertFalse(any(m[y]))
                        body = next(o for o in e.get_objects() if o['id'] == 'animal_body')
                        self.assertLessEqual(body['y'] + body['height'] // 2, 26)
                        egg = [o for o in e.get_objects() if o['id'] == 'animal_egg']
                        if egg:
                            self.assertEqual(e.find_object(egg[0]['x'], egg[0]['y'])['id'], 'animal_egg')
                            self.assertLess(body['y'] + body['height'] // 2, egg[0]['y'] - egg[0]['height'] // 2)

    def test_hand_on_an_animal_calms_it(self):
        e = self.e
        chicken, sheep = e.pasture_animals['chicken'], e.pasture_animals['sheep']
        with patch('game.pasture.feature.time.monotonic') as clock, \
                patch('game.pasture.feature.random.uniform', return_value=4):
            e.pasture_move_at = None
            clock.return_value = 100
            e.get_state()                                   # both animals: next step at 104, turn at 116
            e.pointer_move(chicken['x'], chicken['y'])      # the hand rests on the chicken
            for now in range(104, 125, 4):
                clock.return_value = now
                e.get_state()
                if now == 104:                              # the due step waits under the hand
                    self.assertEqual((chicken['step'], sheep['step']), (0, 1))
            self.assertEqual(sheep['step'], 6 % 6)          # six steps at 104..124
            self.assertEqual(chicken['step'], 1)            # one step (at 116) under the hand
            self.assertTrue(sheep['facing_left'])           # the sheep turned at 116, the chicken waited
            self.assertFalse(chicken['facing_left'])
            e.pointer_move(0, 0)                            # hand lifted away
            for now in range(128, 141, 4):
                clock.return_value = now
                e.get_state()
            self.assertTrue(chicken['facing_left'])         # turns again (128) and walks again (132, 136, 140)
            self.assertEqual(chicken['step'], 4)

    def test_hand_near_but_not_on_the_animal(self):
        e = self.e
        chicken = e.pasture_animals['chicken']
        self.pasture._breath_offset = 0
        rows = self.pasture.scene_rows('chicken', chicken)
        left = chicken['x'] - len(rows[0]) // 2
        e.last_pointer = (left - 2, chicken['y'])           # two pins beside the drawing: still calming
        self.assertTrue(self.pasture.hand_on('chicken', chicken))
        e.last_pointer = (left - 3, chicken['y'])
        self.assertFalse(self.pasture.hand_on('chicken', chicken))
        e.last_pointer = (None, None)
        self.assertFalse(self.pasture.hand_on('chicken', chicken))

    def test_old_save_positions_move_into_the_new_scene(self):
        e = self.e
        snap = e.snapshot()
        for animal in snap['pasture_animals'].values():
            animal.update(y=12, step=2)                     # the old scene's home row, where the road is now
        e.restore_snapshot(snap)
        for kind, animal in e.pasture_animals.items():
            with self.subTest(kind=kind):
                self.assertEqual((animal['x'], animal['y']), (HOME[kind][0] + STEPS[2][0], HOME[kind][1] + STEPS[2][1]))


if __name__ == '__main__':
    unittest.main()
