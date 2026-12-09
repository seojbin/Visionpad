"""Build data/test2.js for user test 2 (유저테스트 2차) from the game in this working tree.

    .venv\\Scripts\\python.exe tactile-compare\\usertest2\\tools\\build_test2.py

Three parts, all rendered by the current engine (engine/display/icons.py, the game features):

1. Display preference: Village and Home, each in four versions
       menu at the bottom / top  x  furniture engraved (음각) / outlined (외곽선).
   The game draws "bottom + engraved". "Top" moves the bottom icon row (rows 29-39) to rows 0-10, the
   double line to rows 12 and 14 and the scene (rows 0-23) to rows 16-39. "Outlined" turns every
   engraved piece of furniture (objects marked filled_by_design) inside out: its silhouette's edge
   stays raised, the raised interior is lowered and the engraved (lowered) detail lines are raised.
2. Icon kind test: the same 12 meanings in three frame styles, 13 x 11 slots on the game's grid:
       narrow   - the frame's vertical sides doubled instead of widening the interior (interior 9 x 9);
                  a symbol that gains from the two extra rows gets its own 7-wide, 7-tall drawing,
                  the others keep their drawing from before the frames grew (7 x 5 at most)
       big      - the game's frame (outline on the slot edge) and its 9 x 7 symbols
       frameless- the game's 9 x 7 symbols without a frame
3. Minigames: the first screen of each minigame, for the per-minigame cards.

The game is not changed.
"""
import json
import random
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
OUT = HERE.parent / "data" / "test2.js"
sys.path.insert(0, str(REPO))

from engine.config import load_config                      # noqa: E402
from engine.core.engine import GameEngine                   # noqa: E402
from engine.display.icons import DIVIDER_ROWS, SCENE_BOTTOM, SYMBOLS, IconGrid   # noqa: E402
from engine.tools import tactile_audit                      # noqa: E402

W, H = 60, 40

# The 12 meanings of user test 1 (same order: items / objects and money / people and movement).
ICONS = [
    ("seed", "씨앗"), ("crop", "작물"), ("fish", "물고기"), ("mineral", "광물"),
    ("coin", "동전"), ("bed", "침대"), ("pot", "냄비"), ("page", "문서"),
    ("person", "사람"), ("bag", "가방"), ("arrow_up", "위로 이동"), ("arrow_down", "아래로 이동"),
]

# Drawings from before the frames grew (commit d1cb834, at most 7 x 5): used in the narrow frame by
# the symbols that gain nothing from two more rows (wide, flat shapes).
SMALL = {
    "fish": ("0111001", "1000110", "1000100", "1000110", "0111001"),
    "bed": ("1000000", "1110000", "1111111", "1000001"),
}
# Narrow frame: 7-wide, 7-tall versions of the game's wider symbols (the interior is 9 x 9).
TALL = {
    "crop": ("1001001", "0101010", "0011100", "0001000", "0001000", "0001000", "0011100"),
    "mineral": ("0001000", "0010100", "0100010", "1000001", "0100010", "0010100", "0001000"),
    "pot": ("0011100", "1111111", "0100010", "0100010", "0100010", "0100010", "0111110"),
    "bag": ("1000001", "1000001", "1000001", "1000001", "0100010", "0100010", "0011100"),
}

VARIANTS = [
    ("narrow", "세로 이중선 프레임", "프레임 가로를 넓히는 대신 세로 변을 두 줄로. 늘어난 세로 칸을 쓰는 아이콘은 새 7×7, 아니면 이전 아이콘"),
    ("big", "큰 프레임 · 큰 아이콘", "게임과 같은 13×11 프레임, 9×7 아이콘"),
    ("frameless", "프레임 없음 · 큰 아이콘", "프레임 없이 9×7 아이콘만"),
]

# Minigames: (key, Korean title, audit scenario name or None when it has no screen of its own).
MINIGAMES = [
    ("water", "물주기", "water minigame"),
    ("fertilizer", "비료 주기", "fertilizer minigame"),
    ("harvest", "수확", "harvest"),
    ("cooking", "요리", "cooking"),
    ("mine", "광산 (채광)", "mine"),
    ("fishing", "낚시", "fishing lake"),
    ("egg", "달걀 모으기", "egg collecting"),
    ("shearing", "양털 깎기", "shearing"),
    ("roulette", "룰렛 (상점)", None),
]

SCENES = [("town", "마을", "town"), ("home", "집", "home")]


def blank():
    return [[0] * W for _ in range(H)]


def put(grid, x, y):
    if 0 <= x < W and 0 <= y < H:
        grid[y][x] = 1


def pattern(grid, cx, cy, rows):
    if not rows:
        return
    w, h = max(map(len, rows)), len(rows)
    for dy, row in enumerate(rows):
        for dx, ch in enumerate(row):
            if ch == "1":
                put(grid, cx + dx - w // 2, cy + dy - h // 2)


def keep(o):
    return {k: o.get(k) for k in ("id", "type", "label", "x", "y", "width", "height", "hit_width", "hit_height")
            if o.get(k) is not None}


def rows_of(grid):
    return ["".join(map(str, r)) for r in grid]


# ---------- 1. display versions ----------

def furnish(e):
    random.seed(1)
    pets = e.registry.features["pets"]
    pets.adopt("cat")
    e.houseplant.update(species=e.houseplant.get("species") or "sunflower", stage="flower")


def box(o):
    w, h = int(o.get("width") or o.get("hit_width") or 1), int(o.get("height") or o.get("hit_height") or 1)
    left, top = round(o["x"]) - w // 2, round(o["y"]) - h // 2
    return left, top, left + w - 1, top + h - 1


def outline(grid, o):
    """Engraved block -> outline: edge of the silhouette raised, raised interior lowered, engraved lines raised."""
    l, t, r, b = box(o)
    l, t, r, b = max(0, l - 1), max(0, t - 1), min(W - 1, r + 1), min(H - 1, b + 1)
    # Outside = lowered pins reachable from the box edge without crossing a raised pin.
    outside, stack = set(), [(x, y) for x in range(l, r + 1) for y in (t, b)] + [(x, y) for y in range(t, b + 1) for x in (l, r)]
    while stack:
        x, y = stack.pop()
        if (x, y) in outside or not (l <= x <= r and t <= y <= b) or grid[y][x]:
            continue
        outside.add((x, y))
        stack += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    inside = {(x, y) for x in range(l, r + 1) for y in range(t, b + 1) if (x, y) not in outside}
    edge = {(x, y) for x, y in inside if any((x + dx, y + dy) not in inside
                                              for dx in (-1, 0, 1) for dy in (-1, 0, 1))}
    for x, y in inside:
        grid[y][x] = 1 if (x, y) in edge else 1 - grid[y][x]


def move_menu_to_top(grid, objects):
    """Bottom icon row (29-39) -> rows 0-10, double line -> rows 12 and 14, scene (0-23) -> rows 16-39."""
    shift_scene = H - 1 - SCENE_BOTTOM             # 16
    top = blank()
    for y in range(H):
        for x in range(W):
            if not grid[y][x]:
                continue
            if y >= 29:
                top[y - 29][x] = 1
            elif y <= SCENE_BOTTOM:
                top[y + shift_scene][x] = 1
    for y in (12, 14):
        for x in range(W):
            top[y][x] = 1
    moved = []
    for o in objects:
        o = dict(o)
        o["y"] = o["y"] - 29 if o["y"] >= 29 else o["y"] + shift_scene
        moved.append(o)
    return top, moved


def display_versions():
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        for key, _title, location in SCENES:
            e = GameEngine(load_config("game"), save_dir=tmp)
            furnish(e)
            e.current_location = location
            e.set_page(location)
            e.render()
            grid = [[1 if v else 0 for v in row] for row in e.dotpad.to_list()]
            objects = [o for o in e.get_objects() if o.get("x") is not None and o.get("y") is not None]
            stray = [y for y in range(SCENE_BOTTOM + 1, 29) if y not in DIVIDER_ROWS and any(grid[y])]
            if stray:
                print(f"warning: {key}: pins between the scene and the menu on rows {stray}")
            engraved = [o for o in objects if o.get("filled_by_design") and o.get("grid_slot") is None]
            if not engraved:
                print(f"warning: {key}: no engraved furniture (filled_by_design) found")
            outlined = [r[:] for r in grid]
            for o in engraved:
                outline(outlined, o)
            kept = [keep(o) for o in objects]
            versions = {}
            for furniture, g in (("engraved", grid), ("outline", outlined)):
                versions[f"bottom_{furniture}"] = {"dots": rows_of(g), "objects": kept}
                top, moved = move_menu_to_top(g, kept)
                versions[f"top_{furniture}"] = {"dots": rows_of(top), "objects": moved}
            out[key] = versions
    return out


# ---------- 2. icon frames ----------

def symbol(name, variant):
    big = SYMBOLS[name]
    if variant != "narrow":
        return big
    if name in TALL:
        return TALL[name]
    if max(map(len, big)) <= 7:
        return big
    return SMALL[name]


def icon_variants():
    grid = IconGrid()
    out = {}
    for variant, title, desc in VARIANTS:
        dots = blank()
        objects = []
        cells = []
        for i, (name, label) in enumerate(ICONS):
            row, col = divmod(i, grid.columns)
            cx, cy = grid.slot(row, col)
            x0, y0 = cx - grid.width // 2, cy - grid.height // 2
            cell = blank()
            if variant in ("narrow", "big"):
                for x in range(x0, x0 + grid.width):
                    put(cell, x, y0)
                    put(cell, x, y0 + grid.height - 1)
                sides = (x0, x0 + 1, x0 + grid.width - 2, x0 + grid.width - 1) if variant == "narrow" else (x0, x0 + grid.width - 1)
                for x in sides:
                    for y in range(y0, y0 + grid.height):
                        put(cell, x, y)
            rows = symbol(name, variant)
            pattern(cell, cx, cy, rows)
            for y in range(H):
                for x in range(W):
                    dots[y][x] |= cell[y][x]
            cells.append(["".join(str(cell[y][x]) for x in range(x0, x0 + grid.width))
                          for y in range(y0, y0 + grid.height)])
            objects.append(dict(id=f"slot_{i}", type=name, label=label, x=cx, y=cy, width=grid.width,
                                height=grid.height, hit_width=grid.width - 2, hit_height=grid.height - 2,
                                size=f"{max(map(len, rows))}x{len(rows)}"))
        out[variant] = {"title": title, "desc": desc, "dots": rows_of(dots), "objects": objects, "cells": cells}
    return out


# ---------- 3. minigames ----------

def minigame_frames():
    scenarios = dict(tactile_audit.scenarios())
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        for key, title, scenario in MINIGAMES:
            entry = {"key": key, "title": title}
            setup = scenarios.get(scenario) if scenario else None
            if setup:
                e = GameEngine(load_config("game"), save_dir=tmp)
                try:
                    random.seed(1)
                    setup(e)
                    e.render()
                    entry["dots"] = rows_of([[1 if v else 0 for v in row] for row in e.dotpad.to_list()])
                    entry["objects"] = [keep(o) for o in e.get_objects() if o.get("x") is not None and o.get("y") is not None]
                except tactile_audit.PageMissing:
                    print(f"warning: minigame {key}: page missing")
            out.append(entry)
    return out


def main():
    import subprocess
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--", "engine", "game"],
                           capture_output=True, text=True).stdout.strip()
    data = {
        "commit": commit + ("+" if dirty else ""),
        "scenes": [{"key": k, "title": t} for k, t, _l in SCENES],
        "display": display_versions(),
        "iconMeanings": [{"symbol": n, "label": l} for n, l in ICONS],
        "iconVariants": [{"key": k, "title": t, "desc": d} for k, t, d in VARIANTS],
        "icons": icon_variants(),
        "minigames": minigame_frames(),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("// Generated by tools/build_test2.py. Do not edit by hand.\nwindow.TEST2_DATA = "
                   + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(REPO)} (engine {data['commit']})")


if __name__ == "__main__":
    main()
