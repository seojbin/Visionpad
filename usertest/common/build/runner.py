"""Render one version with the engine of the folder it runs in (a commit's snapshot, see snapshot.py).

    python -I runner.py <snapshot root> <request.json> <frames.json>

request  {"kind": "capture", "page": [scenario names], "prepare": [step names], "settings"?: {path: value}}
         {"kind": "iconset", "symbols": [{name, label?, rows?}], "frame": "single"|"double_side"|"none"}

Uses only APIs that every engine since user test 2 has (GameEngine, load_config, tactile_audit.scenarios,
IconGrid.slot, the shared symbol table), so it runs unchanged on older commits. Saves go to a temporary
folder; the game's own saves are never read or written.

A capture's `settings` replace values in this commit's engine/config/game.json ("a.b.c": value sets
config["a"]["b"]["c"]) for the engine and for tactile_audit (whose inventory scenarios follow the
config's grid). Every path must already be in that game.json; an unknown one stops the build. Without
settings the config is loaded exactly as before.

A capture seeds `random` with 1 before the engine is built (so what the engine places at start-up, such
as the day's mine rocks, is the same on every build of every version), seeds it with 1 again, runs the
`prepare` steps (PREPARE), then the tactile_audit scenario, then renders, as
usertest2/tools/build_test2.py does for its display versions (the second seed keeps their results). Objects keep the fields
the test page and the transforms use.

An icon set draws each symbol in its own slot of the game's 3 x 4 grid (IconGrid), with the frame
drawn as in build_test2.py: single (one outline on the slot edge), double_side (the two vertical sides
doubled, interior 9 wide) or none. Twelve symbols per page.
"""
import json
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(ROOT))

from engine.config import load_config            # noqa: E402
from engine.core.engine import GameEngine          # noqa: E402

W, H = 60, 40
KEEP = ("id", "type", "label", "x", "y", "width", "height", "hit_width", "hit_height",
        "filled_by_design", "grid_slot", "tts")


def keep(o):
    return {k: o.get(k) for k in KEEP if o.get(k) is not None}


def rows_of(grid):
    return ["".join("1" if v else "0" for v in row) for row in grid]


# ---- capture ----

def adopt_cat(e):
    e.registry.features["pets"].adopt("cat")


def houseplant_flower(e):
    e.houseplant.update(species=e.houseplant.get("species") or "sunflower", stage="flower")


# Steps a capture may run before its scenario (usertest2's furnished home and village: a cat, a flowering plant).
PREPARE = {"adopt_cat": adopt_cat, "houseplant_flower": houseplant_flower}


def apply_settings(config, settings):
    """config with each "a.b.c": value of settings set; SystemExit when a path is not in config."""
    for path, value in settings.items():
        node, keys = config, path.split(".")
        for i, key in enumerate(keys):
            if not isinstance(node, dict) or key not in node:
                raise SystemExit(f"unknown setting {path!r}: {'.'.join(keys[:i + 1])} is not in this commit's "
                                 f"engine/config/game.json")
            if i == len(keys) - 1:
                node[key] = value
            else:
                node = node[key]
    return config


def capture(request):
    from engine.tools import tactile_audit
    settings = request.get("settings") or {}

    def game_config():
        return apply_settings(load_config("game"), settings)
    if settings:
        game_config()                          # an unknown path stops here, before any rendering
        # tactile_audit loads the config itself (inventory pages follow its grid): give it the same one.
        tactile_audit.load_config = lambda name, root=None: game_config() if name == "game" else load_config(name, root)
    scenarios = dict(tactile_audit.scenarios())
    unknown = [p for p in request["page"] if p not in scenarios]
    if unknown:
        raise SystemExit(f"no tactile_audit scenario {unknown} at this commit; known: {sorted(scenarios)}")
    steps = request.get("prepare") or []
    bad = [s for s in steps if s not in PREPARE]
    if bad:
        raise SystemExit(f"unknown prepare steps {bad}; known: {sorted(PREPARE)}")
    pages = []
    with tempfile.TemporaryDirectory(prefix="ut3-capture-") as saves:
        for name in request["page"]:
            random.seed(1)                     # start-up placements (mine rocks) are fixed too
            e = GameEngine(game_config(), save_dir=saves)
            random.seed(1)
            for step in steps:
                PREPARE[step](e)
            scenarios[name](e)
            e.render()
            objects = [keep(o) for o in e.get_objects() if o.get("x") is not None and o.get("y") is not None]
            time_dots = getattr(e, "timepad", None)
            page = {"name": name, "page_id": e.current_page, "dots": rows_of(e.dotpad.to_list()), "objects": objects}
            if time_dots is not None:
                page["time_dots"] = rows_of(time_dots.to_list())
            pages.append(page)
    return {"pages": pages}


# ---- icon set ----

def symbol_table():
    try:
        from engine.display.icons import SYMBOLS
        return SYMBOLS
    except ImportError:
        from engine.display.icons import IconRenderer
        return IconRenderer.PATTERNS


def iconset(request):
    from engine.display.icons import IconGrid
    table, grid, frame = symbol_table(), IconGrid(), request["frame"]
    per_page = grid.rows * grid.columns
    pages, cells, symbols = [], [], []
    for start in range(0, len(request["symbols"]), per_page):
        dots = [[0] * W for _ in range(H)]
        objects = []
        for i, entry in enumerate(request["symbols"][start:start + per_page]):
            name = entry["name"]
            rows = tuple(entry.get("rows") or table[name])
            row, col = divmod(i, grid.columns)
            cx, cy = grid.slot(row, col)
            x0, y0 = cx - grid.width // 2, cy - grid.height // 2
            cell = [[0] * W for _ in range(H)]

            def put(x, y):
                if 0 <= x < W and 0 <= y < H:
                    cell[y][x] = 1
            if frame in ("single", "double_side"):
                for x in range(x0, x0 + grid.width):
                    put(x, y0)
                    put(x, y0 + grid.height - 1)
                sides = (x0, x0 + 1, x0 + grid.width - 2, x0 + grid.width - 1) if frame == "double_side" \
                    else (x0, x0 + grid.width - 1)
                for x in sides:
                    for y in range(y0, y0 + grid.height):
                        put(x, y)
            w, h = max(map(len, rows)), len(rows)
            for dy, r in enumerate(rows):
                for dx, ch in enumerate(r):
                    if ch == "1":
                        put(cx + dx - w // 2, cy + dy - h // 2)
            for y in range(H):
                for x in range(W):
                    dots[y][x] |= cell[y][x]
            cells.append(["".join(str(cell[y][x]) for x in range(x0, x0 + grid.width)) for y in range(y0, y0 + grid.height)])
            label = entry.get("label") or name
            symbols.append({"name": name, "label": label, "size": f"{w}x{h}"})
            objects.append(dict(id=f"slot_{i}", type=name, label=label, x=cx, y=cy, width=grid.width,
                                height=grid.height, hit_width=grid.width - 2, hit_height=grid.height - 2,
                                size=f"{w}x{h}"))
        pages.append({"name": f"symbols {start + 1}-{start + len(objects)}", "dots": rows_of(dots), "objects": objects})
    # Slot boxes of one full page, for the kinds test to place any cell in any slot.
    slots = []
    for i in range(per_page):
        row, col = divmod(i, grid.columns)
        cx, cy = grid.slot(row, col)
        slots.append({"x": cx, "y": cy, "width": grid.width, "height": grid.height,
                      "hit_width": grid.width - 2, "hit_height": grid.height - 2})
    return {"pages": pages, "cells": cells, "symbols": symbols, "slots": slots}


def main():
    request = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    result = {"capture": capture, "iconset": iconset}[request["kind"]](request)
    Path(sys.argv[3]).write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
