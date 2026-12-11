"""Shared demo save: build demo/cheat_save.json, or put it in Save 1 of the local saves folder.

    python engine/tools/demo_save.py            # install: overwrite Save 1 (saves/) with the demo save
    python engine/tools/demo_save.py build      # regenerate demo/cheat_save.json from the current game

The demo save lives outside saves/ (demo/cheat_save.json, committed) so every tester starts from the same
state. Install replaces the newest save file, the one the F3 load page lists as "Save 1"; the file it
replaces is copied to saves/backup/ first (that folder is not listed). With no saves, it creates Save 1.

Everything in the demo state is made through the game's own code paths (shop purchases, adoption with a
voucher and a listed name, flower seeds counted where the prize draw puts them), so names and looks match
a normal game. See demo/README.md for what the save contains.
"""
import argparse
import json
import random
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine.config import load_config
from engine.core.engine import GameEngine
from engine.paths import SAVES_DIR
from engine.services.saves import encode

DEMO_FILE = ROOT / "demo" / "cheat_save.json"
SEED = 2026          # fixed so `build` always writes the same names, looks and yields
DAY = 8
GOLD = 2000
# Enough for every research level still open: seed recovery (copper 3+6), mineral discovery (iron 3+6),
# animal shelter (wool 3+6) and the three field expansions after plot 3 (stone 10+15+20).
MATERIALS = {"stone": 45, "copper": 9, "iron": 9}
WOOL_FOR_RESEARCH = 9
ROULETTE_ITEMS = ("special_feed", "plant_nutrient", "medicine", "gold_pickaxe", "gold_rod")


def build_engine():
    """A game on day 8 with everything a demo needs. Rowan waits for the wool (the last tutorial request);
    handing it over starts the daily requests."""
    random.seed(SEED)
    e = GameEngine(load_config("game"), save_dir=tempfile.mkdtemp())
    f = e.registry.features
    e.day = DAY
    e.resources["coin"] = 10 ** 6                  # the purchases below are paid normally, then set to GOLD

    # Tools from the shop's Tools counter (pickaxe and fishing rod are counts of 1 when bought).
    e.resources["pickaxe"] = 1
    e.resources["fishing_rod"] = 1

    # Pasture: bought at the shop, then one production cycle finished (eggs laid, wool grown).
    pasture = f["pasture"]
    for kind in ("chicken", "sheep"):
        pasture.buy_animal(kind)
        a = e.pasture_animals[kind]
        a.update(ready=True, ready_day=e.day, quantity=pasture.production_quantity(kind))
        if kind == "chicken":
            a["remaining"] = pasture.cycle_days(kind)
        else:
            a["remaining"] = 0

    # Pets: one dog and one cat, adopted with a prize-draw voucher and a name from the naming page.
    pets = f["pets"]
    for species in ("dog", "cat"):
        e.roulette_goods[species + "_voucher"] += 1
        pets.begin_adoption(species)
        index = random.randrange(len(pets.cfg()["names"][species]))
        pets.action(f"name:{index}", None)

    # Demo pets always need medicine, independent of the normal adoption defaults.
    for pet in e.pets:
        pet["sick"] = True

    # Flowers: one seed of each species where the prize draw stores them; the pot stays empty to plant.
    flowers = f["flowers"]
    for species in e.config["flowers"]["species"]:
        flowers.add_seed(species, 1)
    # Prize-draw goods, unused (gold kits not yet applied).
    for key in ROULETTE_ITEMS:
        e.roulette_goods[key] += 2 if key == "medicine" else 1

    # Farm: three plots, as after one field expansion.
    e.unlocked_plot_count = 3
    # Research materials; wool includes one bundle for Rowan's last request.
    for key, amount in MATERIALS.items():
        e.resources[key] = amount
    e.pasture_goods["wool"] = WOOL_FOR_RESEARCH + 1
    e.pasture_goods["animal_feed"] = 10

    # Rowan: every tutorial request done except the wool; the next request after it is the daily one.
    e.rowan_greeted = True
    e.rowan_stage = "wool_requested"
    e.rowan_dialogue = ""

    e.resources["coin"] = GOLD
    e.current_location = e.current_page = "home"
    e._menu_stack.clear()
    e.clear_hover()
    e.render()
    return e


def save_data(state, created=None):
    """The same file layout SaveMixin.save_game writes."""
    created = created or datetime.now(timezone.utc).isoformat()
    return {"version": 1, "created": created, "day": state["day"], "state": encode(state)}


def build(path=DEMO_FILE):
    e = build_engine()
    data = save_data(e.snapshot(), created="2026-12-07T00:00:00+00:00")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=1) + "\n", encoding="utf-8")
    return path


def slot_one(save_dir):
    """The file the load page shows first (SaveMixin.list_saves: newest name, version 1)."""
    for path in sorted(save_dir.glob("save_*.json"), reverse=True):
        try:
            if json.loads(path.read_text(encoding="utf-8")).get("version") == 1:
                return path
        except (OSError, ValueError):
            continue
    return None


def install(save_dir=SAVES_DIR, source=DEMO_FILE):
    """Write the demo save over Save 1 (backing the old file up), or create Save 1. Returns (target, backup)."""
    data = json.loads(Path(source).read_text(encoding="utf-8"))
    if data.get("version") != 1:
        raise ValueError("demo save has an unknown version")
    data["created"] = datetime.now(timezone.utc).isoformat()
    save_dir = Path(save_dir)
    save_dir.mkdir(parents=True, exist_ok=True)
    target, backup = slot_one(save_dir), None
    if target is not None:
        backup = save_dir / "backup" / target.name
        backup.parent.mkdir(exist_ok=True)
        shutil.copy2(target, backup)
    else:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
        target = save_dir / f"save_{stamp}_{uuid4().hex[:8]}.json"
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    temp.replace(target)
    return target, backup


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", nargs="?", default="install", choices=("install", "build"))
    args = parser.parse_args(argv)
    if args.command == "build":
        print(f"Wrote {build().relative_to(ROOT)}")
        return 0
    target, backup = install()
    print(f"Demo save is now Save 1: {target.relative_to(ROOT)}")
    if backup:
        print(f"The previous Save 1 was copied to {backup.relative_to(ROOT)}")
    print("In the game press F3 (load) and choose Save 1.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
