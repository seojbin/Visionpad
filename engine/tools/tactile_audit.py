"""Render the main pages and check them against the tactile design rules (engine/display/tactile.py).

    python engine/tools/tactile_audit.py            # list problems per page
    python engine/tools/tactile_audit.py --show     # also print every page as dots (# raised, . lowered)
    python engine/tools/tactile_audit.py --png DIR  # also save every page as a picture, with and without object boxes
    python engine/tools/tactile_audit.py --symbol-set small --only inventory   # inventory pages, small symbols
    python engine/tools/tactile_audit.py --grid 2x3 --only inventory           # inventory pages, 2x3 grid
    python engine/tools/tactile_audit.py --frame-style lattice --only inventory # inventory pages, lattice
    python engine/tools/tactile_audit.py --icon-frame-style single              # every other page's icons, single frames

--symbol-set overrides engine/config/game.json interaction.inventory.symbol_set (big, narrow, small),
--grid interaction.inventory.grid (2x4, 2x3) and --frame-style interaction.inventory.frame_style (single,
double_side, double_side_out, none, lattice, cross, cross_mid) for the run, and --icon-frame-style
interaction.icons.frame_style (the same names) for every other page's icon grid; --only keeps the scenarios
whose name contains the text. Uses a temporary save folder; never touches real saves. The shared test
engine/tests/python/display/test_tactile_rules.py runs the same scenarios, and the inventory ones once
per grid, symbol set and frame style.
"""
import argparse
import sys
import tempfile
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from engine.config import load_config
from engine.core.engine import GameEngine
from engine.display import tactile
from engine.items import FrameStyle, SymbolSet
from game.inventory.feature import GRIDS

# Objects that must stand alone: every selectable shape on a map scene and every framed icon.
ISOLATED_TYPES = frozenset((
    "home_hitbox", "town_hitbox", "shop_hitbox", "animal_hitbox", "node", "plot", "farm_hitbox", "pasture_exit",
    "guide_animal", "mine_hitbox", "fishing_hitbox",
))
# Pages whose task is to raise or clear a field of targets (minigames) may show solid areas.
# The mine keeps its filled rocks with damage patterns (owner decision: the filled rock and its cracks
# read better than an outline there).
SOLID_PAGES = frozenset(("mine", "water_minigame", "fertilizer_minigame", "harvest", "cooking", "shearing", "egg_collect"))
# Inventory frame styles whose item frames join their neighbours on purpose: double_side_out doubles the
# vertical sides outward, so neighbouring frames meet in the gap and are felt as one solid bar between
# the items (the design being tried). Exempt from "framed icons stand alone" for the inventory's item
# entries only: their frames may touch each other. Their symbols, inner boxes and the tabs keep every rule.
JOINED_FRAME_STYLES = frozenset((FrameStyle.DOUBLE_SIDE_OUT,))


class PageMissing(Exception):
    """The scenario's page is not registered in this checkout."""


def _owned_animals(e):
    pets = e.registry.features["pets"]
    pets.adopt("cat")
    pets.adopt("dog")
    for kind in ("chicken", "sheep"):
        e.pasture_animals[kind]["owned"] = True


def _own_every_item(e):
    for item in e.registry.items.all():
        item.store.add(e, 1)


def owned_inventory_pages(grid=None):
    """(scenario name, page index) for every inventory page with every item owned, named by tab:
    "inventory, every item owned: Food page 1". grid: the inventory grid (default: the config's).
    Empty when this checkout has no inventory."""
    with tempfile.TemporaryDirectory() as tmp:
        e = GameEngine(game_config(grid=grid), save_dir=tmp)
        if "inventory" not in e.registry.pages:
            return []
        from game.inventory.feature import TABS
        _own_every_item(e)
        result, seen = [], {}
        for index, (tab, _) in enumerate(e.registry.features["inventory"].pages()):
            seen[tab] = seen.get(tab, 0) + 1
            result.append((f"inventory, every item owned: {TABS[tab][0]} page {seen[tab]}", index))
        return result


def scenarios(grid=None):
    """(name, setup(engine)) pairs; each setup leaves the engine on the page to check. grid: the
    inventory grid the engines will use, which sets how many inventory pages there are."""
    def page(name, before=None):
        def setup(e):
            if name not in e.registry.pages and name != "load_game":
                raise PageMissing(name)
            if before:
                before(e)
            e.set_page(name)
            if name in ("home", "town", "farm", "mine", "fishing", "pasture"):
                e.current_location = name
        return setup

    def night(e):
        e.day_ended = True
        e.current_location = "home"
        e.set_page("home")

    def planted(e):
        e.farm_plots["plot_1"].update(seed_id="tomato", growth=2, watered=True)

    def pet_detail(e):
        _owned_animals(e)
        e.pet_selected = e.pets[0]["id"]
        e.set_page("pet_detail")

    def animal_detail(e):
        _owned_animals(e)
        e.pasture_selected = "sheep"
        e.set_page("animal_detail")

    def stocked(e):
        r = e.resources
        r["coin"] = 500
        r["fertilizer"] = 3
        for group in ("seeds", "crops", "foods"):
            for key in list(r[group])[:4]:
                r[group][key] = 2
        for mineral in ("stone", "copper", "iron", "diamond"):
            r[mineral] = 2
        r["pickaxe"] = 1

    def inventory_page(index):
        def setup(e):
            stocked(e)
            e.set_page("inventory")
            for _ in range(index):
                e.perform_action("inventory_page:1", {})
        return setup

    def owned_inventory_page(index):
        def setup(e):
            _own_every_item(e)
            e.set_page("inventory")
            e.inventory_page = index
        return setup

    def plot(e):
        planted(e)
        e.current_location = "farm"
        e.perform_action("open_plot_detail:plot_1", {})

    def symbol_page(index):
        def setup(e):
            page_id = f"guide_symbols_{index + 1}"
            if page_id not in e.registry.pages:
                raise PageMissing(page_id)
            e.set_page(page_id)
        return setup

    def flower(stage, page_name):
        def setup(e):
            if "flower_detail" not in e.registry.pages:
                raise PageMissing("flower_detail")
            e.houseplant.update(species=e.houseplant.get("species") or "sunflower", stage=stage)
            e.set_page(page_name)
            e.current_location = "home"
        return setup

    def via(page_name, *steps):
        """Reach a page the way the game does (a sequence of actions); skip it if the game refuses."""
        def setup(e):
            if page_name not in e.registry.pages:
                raise PageMissing(page_name)
            for step in steps:
                if callable(step):
                    step(e)
                else:
                    e.perform_action(step, {})
            if e.current_page != page_name:
                raise PageMissing(page_name)
        return setup

    def at(location):
        def setup(e):
            e.current_location = location
            e.set_page(location)
        return setup

    def mature(e):
        e.farm_plots["plot_1"].update(seed_id="tomato", growth=9, watered=True, mature=True)

    def watered(e):
        planted(e)
        e.resources["fertilizer"] = 3

    def ready(kind):
        def setup(e):
            _owned_animals(e)
            e.pasture_animals[kind]["ready"] = True
            e.pasture_selected = kind
            e.current_location = "pasture"
            e.set_page("animal_detail")
        return setup

    def cooking_ready(e):
        e.current_location = "home"
        e.set_page("home")
        recipes = e.config.get("recipes", {})
        cooking = e.registry.features["cooking"]
        for rid, cfg in recipes.items():
            if cfg.get("quest_only") or cfg.get("seafood") or cfg.get("hidden_recipe") or len(cfg.get("ingredients", {})) < 2:
                continue
            for seed_id, needed in cfg["ingredients"].items():
                e.resources.setdefault("crops", {})[seed_id] = int(needed) + 1
            if cooking.can_craft(rid):
                e.perform_action("open_recipes", {})
                e.perform_action(f"select_recipe:{rid}", {})
                for seed_id in cfg["ingredients"]:
                    e.perform_action(f"toggle_ingredient:{seed_id}", {})
                e.perform_action("start_cooking", {})
                return

    def home_with_pet(e):
        _owned_animals(e)
        e.set_page("home")

    return [
        ("home", page("home")),
        ("home with a pet", home_with_pet),
        ("home at night", night),
        ("village", page("town")),
        ("farm", page("farm", planted)),
        ("map", page("minimap")),
        ("map from the village", lambda e: (setattr(e, "current_location", "town"), e.set_page("minimap"))),
        ("mine", page("mine")),
        ("fishing lake", page("fishing")),
        ("shop", page("shop_choice")),
        ("shop: buy", page("shop_buy")),
        ("shop: sell", page("shop_sell")),
        ("shop: tools", page("shop_tools")),
        ("inventory", page("inventory")),
        *[(f"inventory page {i + 1} (stocked)", inventory_page(i)) for i in range(2)],
        *[(name, owned_inventory_page(index)) for name, index in owned_inventory_pages(grid)],
        ("plot detail", plot),
        ("shop: buy (stocked)", page("shop_buy", stocked)),
        ("shop: sell (stocked)", page("shop_sell", stocked)),
        ("research", page("research")),
        ("recipes", page("recipe_select")),
        ("pets", page("pets", _owned_animals)),
        ("pet detail", pet_detail),
        ("pasture", page("pasture", _owned_animals)),
        ("animal detail", animal_detail),
        *[(f"flower pot ({stage})", flower(stage, "flower_detail")) for stage in ("sprout", "stem", "flower", "withered")],
        ("home with a flower", flower("flower", "home")),
        ("water minigame", via("water_minigame", lambda e: (planted(e), e.farm_plots["plot_1"].update(watered=False)),
                               at("farm"), "start_care:water:plot_1")),
        ("fertilizer minigame", via("fertilizer_minigame", watered, at("farm"), "start_care:fertilizer:plot_1")),
        ("harvest", via("harvest", mature, at("farm"), "start_harvest:plot_1")),
        ("cooking", via("cooking", cooking_ready)),
        ("egg collecting", via("egg_collect", ready("chicken"), "animal:gather")),
        ("shearing", via("shearing", ready("sheep"), "animal:shear")),
        ("Rowan", via("rowan_dialogue", at("town"), "talk_rowan")),
        ("guide", page("guide")),
        *[(f"guide: symbols page {i + 1}", symbol_page(i)) for i in range(5)],
        *[(f"guide: animal {k}", page(f"guide_animal_{k}")) for k in ("cat", "dog", "chicken", "sheep")],
    ]


def every_page_scenarios(covered):
    """Every registered page not already in scenarios(), opened with owned animals and stocked items,
    so a page added later is checked too."""
    with tempfile.TemporaryDirectory() as tmp:
        pages = sorted(GameEngine(load_config("game"), save_dir=tmp).registry.pages)

    def opener(name):
        def setup(e):
            _owned_animals(e)
            e.set_page(name)
        return setup
    return [(f"page {name}", opener(name)) for name in pages if name not in covered]


def all_scenarios(grid=None):
    named = scenarios(grid)
    covered = set()
    with tempfile.TemporaryDirectory() as tmp:
        for _, setup in named:
            e = GameEngine(load_config("game"), save_dir=tmp)
            try:
                setup(e)
            except PageMissing:
                continue
            covered.add(e.current_page)
    return named + every_page_scenarios(covered)


def icon_symbols(e, objects):
    """Distinct symbol drawings among the framed icons on the page (the frame alone does not count)."""
    found = set()
    for obj in objects:
        if obj.get("type") not in e.icons.types:
            continue
        skip = e.registry.icon_skips.get(obj.get("type"))
        if skip and skip(obj):
            continue
        spec = e.icons.spec(obj)
        if spec.frame == "double_rectangle":
            found.add(("double frame",))
            continue
        rows = tuple(spec.pattern or e.icons.PATTERNS.get(spec.symbol, ()))
        if rows:
            found.add(rows)
    return found


def joined_frames(e, objects):
    """Ids of the objects whose frames may join (JOINED_FRAME_STYLES): the inventory's item entries
    while the inventory is open in such a style; empty otherwise."""
    if e.current_page != "inventory" or getattr(e, "inventory_frame_style", None) not in JOINED_FRAME_STYLES:
        return frozenset()
    return frozenset(o["id"] for o in objects if o.get("type") == "resource" and o["id"].startswith("inventory_"))


def check(e):
    with tactile.SymbolTrace(e) as trace:
        e.render()
    objects = e.get_objects()
    joined = joined_frames(e, objects)
    allow_solid = e.current_page in SOLID_PAGES
    problems = tactile.audit(e.dotpad.to_list(), [o for o in objects if o.get("id") not in joined],
                             ISOLATED_TYPES | ICON_TYPES(e), allow_solid=allow_solid, fill_types=ISOLATED_TYPES)
    problems.extend(trace.contacts(e.dotpad.to_list(), joined=joined))
    symbols = icon_symbols(e, objects)
    if len(symbols) > tactile.MAX_SYMBOLS_PER_PAGE:
        problems.append(f"{len(symbols)} different icon symbols on one page (at most {tactile.MAX_SYMBOLS_PER_PAGE})")
    return problems


def ICON_TYPES(e):
    """Framed icons must stand alone too (their frame plus one lowered pin)."""
    return frozenset(e.icons.types)


def write_png(path, matrix, cell=12, boxes=()):
    """Save a page as a picture of the pins (raised: large light dot; lowered: small dark dot), using
    only the standard library. `boxes` are object boxes (left, top, right, bottom) outlined in blue,
    so a reviewer can see where each selectable area is."""
    import struct
    import zlib

    height, width = len(matrix), len(matrix[0]) if matrix else 0
    w, h = width * cell, height * cell
    background, raised, lowered, box_colour = (44, 48, 44), (240, 236, 222), (90, 96, 90), (80, 150, 230)
    pixels = [[background] * w for _ in range(h)]
    r_big, r_small, c = cell * 0.36, cell * 0.09, (cell - 1) / 2
    for y in range(height):
        for x in range(width):
            radius, colour = (r_big, raised) if matrix[y][x] else (r_small, lowered)
            for py in range(cell):
                for px in range(cell):
                    if (px - c) ** 2 + (py - c) ** 2 <= radius ** 2:
                        pixels[y * cell + py][x * cell + px] = colour
    for left, top, right, bottom in boxes:
        x1, y1 = max(0, left * cell), max(0, top * cell)
        x2, y2 = min(w - 1, (right + 1) * cell - 1), min(h - 1, (bottom + 1) * cell - 1)
        for px in range(x1, x2 + 1):
            pixels[y1][px] = pixels[y2][px] = box_colour
        for py in range(y1, y2 + 1):
            pixels[py][x1] = pixels[py][x2] = box_colour
    raw = b"".join(b"\x00" + bytes(v for p in row for v in p) for row in pixels)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def game_config(symbol_set=None, grid=None, frame_style=None, icon_frame_style=None):
    """The game configuration, with interaction.inventory.symbol_set, .grid and .frame_style, and
    interaction.icons.frame_style, replaced when given."""
    config = load_config("game")
    if icon_frame_style is not None:
        config.setdefault("interaction", {}).setdefault("icons", {})["frame_style"] = str(FrameStyle(icon_frame_style))
    inventory = config.setdefault("interaction", {}).setdefault("inventory", {})
    if symbol_set is not None:
        inventory["symbol_set"] = str(SymbolSet(symbol_set))
    if grid is not None:
        inventory["grid"] = grid
    if frame_style is not None:
        inventory["frame_style"] = str(FrameStyle(frame_style))
    return config


def run(show=False, out=print, png_dir=None, symbol_set=None, only=None, grid=None, frame_style=None,
        icon_frame_style=None):
    """Check every scenario (only: those whose name contains this text) and return the problem count.
    symbol_set, grid and frame_style override the inventory's symbol set, grid and frame style for the run;
    icon_frame_style the frame style of every other page's icon grid."""
    total = 0
    if png_dir:
        Path(png_dir).mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for number, (name, setup) in enumerate(all_scenarios(grid), 1):
            if only and only not in name:
                continue
            e = GameEngine(game_config(symbol_set, grid, frame_style, icon_frame_style), save_dir=tmp)
            try:
                setup(e)
            except PageMissing:
                continue  # page not registered in this checkout
            problems = check(e)
            total += len(problems)
            out(f"{name} ({e.current_page}): {'ok' if not problems else f'{len(problems)} problem(s)'}")
            for problem in problems:
                out(f"    - {problem}")
            if show:
                for row in e.dotpad.to_list():
                    out("    " + "".join("#" if v else "." for v in row))
            if png_dir:
                slug = "".join(ch if ch.isalnum() else "_" for ch in name).strip("_")
                boxes = [tactile.object_box(o) for o in e.get_objects()
                         if o.get("x") is not None and not o.get("skip_grid_box")]
                write_png(Path(png_dir) / f"{number:02d}_{slug}.png", e.dotpad.to_list())
                write_png(Path(png_dir) / f"{number:02d}_{slug}_boxes.png", e.dotpad.to_list(), boxes=boxes)
    return total


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--show", action="store_true", help="print each page as dots")
    parser.add_argument("--png", metavar="DIR", help="also save each page as a picture of the pins (for a visual dot review)")
    parser.add_argument("--symbol-set", choices=[str(s) for s in SymbolSet],
                        help="inventory symbol set for this run (default: the one in engine/config/game.json)")
    parser.add_argument("--grid", choices=list(GRIDS),
                        help="inventory grid for this run (default: the one in engine/config/game.json)")
    parser.add_argument("--frame-style", choices=[str(s) for s in FrameStyle],
                        help="inventory frame style for this run (default: the one in engine/config/game.json)")
    parser.add_argument("--icon-frame-style", choices=[str(s) for s in FrameStyle],
                        help="frame style of every other page's icon grid (default: the one in engine/config/game.json)")
    parser.add_argument("--only", metavar="TEXT", help="check only the scenarios whose name contains TEXT")
    args = parser.parse_args()
    try:
        total = run(args.show, png_dir=args.png, symbol_set=args.symbol_set, only=args.only,
                    grid=args.grid, frame_style=args.frame_style,
                    icon_frame_style=args.icon_frame_style)
    except ValueError as error:                # a setting the game refuses at load
        print(error)
        return 2
    print(f"{total} problem(s).")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
