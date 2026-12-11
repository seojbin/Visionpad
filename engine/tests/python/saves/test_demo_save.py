"""Shared demo save (demo/cheat_save.json, engine/tools/demo_save.py; demo/README.md)."""
import json
import tempfile
import unittest
from pathlib import Path

from engine.config import load_config
from engine.core.engine import GameEngine
from engine.services.saves import decode
from engine.tools import demo_save


class DemoSaveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.saves = Path(self.tmp.name)

    def loaded(self):
        data = json.loads(demo_save.DEMO_FILE.read_text(encoding="utf-8"))
        e = GameEngine(load_config("game"), save_dir=self.saves / "engine")
        e.restore_snapshot(decode(data["state"]))
        return e

    def test_committed_save_loads_with_the_demo_contents(self):
        """If this fails after a save-format change, run `python engine/tools/demo_save.py build`."""
        e = self.loaded()
        self.assertEqual(e.resources["coin"], demo_save.GOLD)
        self.assertEqual(e.unlocked_plot_count, 3)
        self.assertEqual(e.rowan_stage, "wool_requested")
        for kind, a in e.pasture_animals.items():
            with self.subTest(animal=kind):
                self.assertTrue(a["owned"] and a["ready"] and a["quantity"] >= 1)
        self.assertEqual(sorted(p["species"] for p in e.pets), ["cat", "dog"])
        self.assertEqual(e.roulette_goods["medicine"], 2)
        pet_cfg = e.config["pets"]["names"]
        for pet in e.pets:
            self.assertTrue(pet["sick"], "Demo pets must start sick so medicine can be demonstrated")
            species, name = pet["name"].split(" ", 1)
            self.assertEqual(species.lower(), pet["species"])
            self.assertIn(name, pet_cfg[pet["species"]])          # a name from the naming page
        self.assertEqual(e.flower_seeds, 1)
        self.assertTrue(all(n == 1 for n in e.flower_seed_stock.values()))
        self.assertEqual(e.houseplant["stage"], "empty")
        self.assertGreaterEqual(e.pasture_goods["wool"], 10)

    def test_the_wool_starts_rowans_daily_requests(self):
        e = self.loaded()
        e.travel_to("town")
        e.registry.features["village"].talk()
        self.assertEqual(e.current_page, "rowan_submit")
        e.perform_action("rowan_submit:animal_product:wool", {})
        self.assertEqual(e.rowan_stage, "all_done")
        e.return_to_scene()
        result = e.registry.features["village"].talk()
        self.assertIn("today's supplies", result["tts"])

    def test_install_overwrites_save_one_and_keeps_a_backup(self):
        e = GameEngine(load_config("game"), save_dir=self.saves)
        e.save_game()
        e.save_game()
        before = e.list_saves()
        target, backup = demo_save.install(self.saves)
        after = e.list_saves()
        self.assertEqual(len(after), len(before))
        self.assertEqual(after[0]["id"], before[0]["id"])           # same slot, new contents
        self.assertEqual(after[0]["day"], demo_save.DAY)
        # The old Save 1 is kept in saves/backup/ (not listed: the count above is unchanged).
        self.assertEqual(backup.parent, self.saves / "backup")
        self.assertEqual(json.loads(backup.read_text(encoding="utf-8"))["day"], before[0]["day"])
        e.open_load_game()
        e.load_game(after[0]["id"])
        self.assertEqual(e.resources["coin"], demo_save.GOLD)

    def test_install_creates_save_one_when_there_are_no_saves(self):
        target, backup = demo_save.install(self.saves / "empty")
        self.assertIsNone(backup)
        self.assertTrue(target.name.startswith("save_"))

    def test_build_reproduces_the_committed_file(self):
        """The file is generated, not hand-edited (fixed seed)."""
        out = self.saves / "cheat_save.json"
        demo_save.build(out)
        self.assertEqual(json.loads(out.read_text(encoding="utf-8")),
                         json.loads(demo_save.DEMO_FILE.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
