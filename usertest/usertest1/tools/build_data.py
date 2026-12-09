"""Build data/frames.js: the same screens and icons before and after the BANA-based tactile redesign.

    python tactile-compare/usertest1/tools/build_data.py             # old = 92e0519, new = 7a0ddf5 (defaults)
    python tactile-compare/usertest1/tools/build_data.py --old A --new B

Each commit is exported with `git archive` into a temporary folder and rendered by its own engine in a
separate Python process, so the pins are exactly what that version drew. The game is not changed.

Graphic pages: Village and Home (pet and flower pot present) with the top row of button icons removed.
Icon pages: the inventory's 12-slot grid (3 rows x 4, same frame), one kind per row; slot N on the old
page and slot N on the new page mean the same thing.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
OUT = HERE.parent / "data" / "frames.js"

OLD_COMMIT = "92e0519"   # last commit before the tactile redesign
NEW_COMMIT = "7a0ddf5"   # "논문기반 아이콘수정": BANA-based icon and graphic redesign

# (key, Korean title, page id, location)
SCENES = [
    ("town", "마을", "town", "town"),
    ("home", "집", "home", "home"),
]

# Inventory grid: 3 rows x 4 slots, one kind per row. (Korean label, old symbol, new symbol)
ICON_ROWS = [
    ("아이템", [("씨앗", "seed", "seed"), ("작물", "crop", "crop"),
               ("물고기", "fish", "fish"), ("광물", "mineral", "mineral")]),
    ("사물·재화", [("동전", "coin", "coin"), ("침대", "bed", "bed"),
                 ("화덕 → 냄비", "stove", "pot"), ("상자 → 문서", "chest", "page")]),
    ("사람·이동", [("로완 → 사람", "rowan", "person"), ("상점 주인 → 가방", "shop_npc", "bag"),
                 ("위로 이동", "nav_up", "arrow_up"), ("아래로 이동", "nav_down", "arrow_down")]),
]

DUMP = r'''
import json, random, sys, tempfile
root = sys.argv[1]
sys.path.insert(0, root)
from engine.config import load_config
from engine.core.engine import GameEngine
from engine.display.icons import IconGrid

job = json.loads(sys.argv[2])
out = {"scenes": {}, "icons": None}

def dots(e):
    return [[1 if v else 0 for v in row] for row in e.dotpad.to_list()]

def furnish(e):
    random.seed(1)
    pets = e.registry.features["pets"]
    pets.adopt("cat")
    pets.adopt("dog")
    e.houseplant.update(species=e.houseplant.get("species") or "sunflower", stage="flower")

def keep(o):
    return {k: o.get(k) for k in ("id", "type", "label", "x", "y", "width", "height", "hit_width", "hit_height")
            if o.get(k) is not None}

with tempfile.TemporaryDirectory() as tmp:
    for key, _title, page, location in job["scenes"]:
        e = GameEngine(load_config("game"), save_dir=tmp)
        furnish(e)
        e.current_location = location
        e.set_page(page)
        e.render()
        grid = dots(e)
        objects = []
        for o in e.get_objects():
            if o.get("x") is None or o.get("y") is None:
                continue
            if o.get("grid_slot") is not None:
                # Top row of button icons: lower every pin of its 12 x 10 slot.
                x0, y0 = round(o["x"]) - o["width"] // 2, round(o["y"]) - o["height"] // 2
                for y in range(max(0, y0), min(40, y0 + o["height"])):
                    for x in range(max(0, x0), min(60, x0 + o["width"])):
                        grid[y][x] = 0
                continue
            objects.append(keep(o))
        out["scenes"][key] = {"dots": ["".join(map(str, r)) for r in grid], "objects": objects}

    e = GameEngine(load_config("game"), save_dir=tmp)
    e.dotpad.clear()
    items = [dict(id=f"slot_{i}", type=sym, label=label, group=group)
             for i, (group, label, sym) in enumerate(job["icons"])]
    placed = IconGrid().place(items)
    for o in placed:
        e.icons.frame(o)
        e.icons.pattern(o["x"], o["y"], e.icons.PATTERNS.get(o["type"], ()))
    out["icons"] = {"dots": ["".join(map(str, r)) for r in dots(e)],
                    "objects": [keep(o) | {"group": o["group"]} for o in placed]}
    table = e.icons.PATTERNS
    out["canonical"] = {n: (table.canonical(n) if hasattr(table, "canonical") else n) for n in job["aliases"]}
print(json.dumps(out))
'''


def export(commit, dest):
    archive = subprocess.run(["git", "-C", str(REPO), "archive", commit], check=True, capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", str(dest)], input=archive, check=True)


def dump(root, icons):
    job = json.dumps({"scenes": [list(s) for s in SCENES], "icons": icons,
                      "aliases": [old for _g, row in ICON_ROWS for _l, old, _n in row]})
    result = subprocess.run([sys.executable, "-c", DUMP, str(root), job], check=True, capture_output=True,
                            text=True, encoding="utf-8", cwd=str(root))
    return json.loads(result.stdout.strip().splitlines()[-1])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--old", default=OLD_COMMIT)
    parser.add_argument("--new", default=NEW_COMMIT)
    args = parser.parse_args()
    data = {"commits": {"old": args.old, "new": args.new},
            "scenes": [{"key": k, "title": t} for k, t, _p, _l in SCENES],
            "iconRows": [{"title": g, "slots": [{"label": l, "old": o, "new": n} for l, o, n in row]}
                         for g, row in ICON_ROWS]}
    with tempfile.TemporaryDirectory() as tmp:
        for side, commit in (("old", args.old), ("new", args.new)):
            root = Path(tmp) / side
            root.mkdir()
            export(commit, root)
            icons = [("", "", o if side == "old" else n) for g, row in ICON_ROWS for l, o, n in row]
            result = dump(root, icons)
            # Korean text is attached here: command-line arguments are not UTF-8 on every Windows setup.
            flat = [(g, l) for g, row in ICON_ROWS for l, _o, _n in row]
            for obj, (group, label) in zip(result["icons"]["objects"], flat):
                obj.update(label=label, group=group)
            data[side] = {"scenes": result["scenes"], "icons": result["icons"]}
            if side == "new":
                # The new symbol table must itself map each retired name to the paired symbol.
                for _g, row in ICON_ROWS:
                    for label, old, new in row:
                        if result["canonical"][old] != new:
                            print(f"warning: new table maps {old!r} to {result['canonical'][old]!r}, not {new!r}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("// Generated by tools/build_data.py. Do not edit by hand.\nwindow.COMPARE_DATA = "
                   + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(REPO)} (old {args.old}, new {args.new})")


if __name__ == "__main__":
    main()
