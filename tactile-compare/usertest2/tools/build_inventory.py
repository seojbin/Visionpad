"""Capture three real inventories without changing the game or its save files.

Run from the repository root with .venv/Scripts/python.exe. Git snapshots run in
separate processes. Two views are exported per version:

  packed  Every page full: the items of each of the four tabs (TABS) in the game's order, the
          tab's last page completed with repeats of that tab's real items (`sampleRepeat`).
          Same items, order and pages in every version.
  native  The real stock only (every registered item owned), the version's own pages.

No page is drawn with on-screen arrows: the test turns pages with the arrow buttons under the
pad (and the pad's panning keys), so the item rows keep the whole screen.

Version A (icon-lab) is shown in the tabbed layout the branch is heading for: four tabs across
the top, over the four item columns (the selected tab open into the page like a folder tab, the
others as bare symbols on the base line), then three rows of four item icons. Each tab has its
own pages; the lower panel shows the page within the tab. The game has five category page groups
(CATEGORY_STYLE): the tool tab holds two of them, general items and minerals/tools/products.

The tabbed layout also comes in the icon lab's frame choices (--frames): "category" (the game's
CATEGORY_STYLE: single frames around symbols, double frames for items without a symbol), "single"
(one frame for every item) and "icons12" (no frames: every page holds only the twelve existing icons
of the icon test, ICONS12, in its order, as an example of frameless icons; not items). A double frame
around a symbol is not offered: its inner outline leaves a 7 x 5 opening, the size of the symbols
themselves, so they would touch it.
"""
import argparse
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parents[1] / "data" / "inventory.js"
DEFAULT_LAB = "934b739ef659ab73f9378c5b9ace1c61e7abbee6"
DEFAULT_OLD = "d1cb834"  # New BANA symbols, before the frame/symbol enlargement in d8bd5e0.
PER_PAGE = 12

# Category page groups (CATEGORY_STYLE page numbers) of the game's own pages: English, Korean, symbol.
GROUPS = {
    1: ("General items", "일반", "tool"),
    2: ("Food", "음식", "pot"),
    3: ("Seeds and crops", "씨앗·작물", "seed"),
    4: ("Fish", "물고기", "fish"),
    5: ("Minerals, tools and products", "광물·도구·생산품", "mineral"),
}
# The four tabs (the design keeps four, one over each item column): English label (speech), Korean
# label, tab symbol, the category page groups shown under it, in this order.
TABS = {
    1: ("General items, tools and materials", "일반·도구·재료", "tool", (1, 5)),
    2: ("Food", "음식", "pot", (2,)),
    3: ("Seeds and crops", "씨앗·작물", "seed", (3,)),
    4: ("Fish", "물고기", "fish", (4,)),
}
# Tabbed layout. Tabs: 11 x 9 pins (x - 5 .. x + 5, rows 1-9) over the item columns, symbol centred
# on row 5, base line on row 9 open under the selected tab. Items: the snapshot's 11 x 9 frames in
# rows 11-19, 21-29, 31-39 (one lowered row between rows and under the base line), columns 4-14,
# 18-28, 32-42, 46-56 (the inventory's own x positions).
ITEM_X = (9, 23, 37, 51)
TAB_X = ITEM_X
TAB_TOP, TAB_Y, BASE_Y = 1, 5, 9
ITEM_Y = (15, 25, 35)


FRAME_MODES = ("category", "single", "icons12")
# The twelve existing icons (user test 2 icon test, tools/build_test2.py ICONS), in its slot order.
ICONS12 = [("seed", "Seed", "씨앗"), ("crop", "Crop", "작물"), ("fish", "Fish", "물고기"), ("mineral", "Mineral", "광물"),
           ("coin", "Gold", "동전"), ("bed", "Bed", "침대"), ("pot", "Pot", "냄비"), ("page", "Document", "문서"),
           ("person", "Person", "사람"), ("bag", "Bag", "가방"), ("arrow_up", "Up", "위로 이동"),
           ("arrow_down", "Down", "아래로 이동")]


def capture(root, manifest=None, tabs=False, frames="category"):
    sys.path.insert(0, str(root))
    from engine.config import load_config
    from engine.core.engine import GameEngine
    from engine.items import CATEGORY_STYLE, Category
    from engine.display.icons import SYMBOLS, FRAMES, IconRenderer
    from engine.items import Frame, style_of
    with tempfile.TemporaryDirectory(prefix="inventory-saves-") as saves:
        e = GameEngine(load_config("game"), save_dir=saves)
        e.inventory_items_per_page = PER_PAGE
        if manifest is None:
            manifest = [{"id": i.id, "label": i.label, "path": list(i.store.path),
                         "count": 20, "category": str(i.category), "group": CATEGORY_STYLE[i.category].page}
                        for i in e.registry.items.all()]
        for item in manifest:
            path = item["path"]
            if len(path) == 1:
                setattr(e, path[0], item["count"])
            else:
                container = getattr(e, path[0])
                for key in path[1:-1]:
                    container = container.setdefault(key, {})
                container[path[-1]] = item["count"]
        e.set_page("inventory")
        e.render()
        own_objects = e.get_objects
        fields = ("id", "type", "label", "tts", "description", "count", "resource_kind",
                  "action", "direction", "x", "y", "width", "height", "hit_width", "hit_height")

        def frame():
            return {"dots": ["".join("1" if v else "0" for v in row) for row in e.dotpad.to_list()],
                    "timeDots": ["".join("1" if v else "0" for v in row) for row in e.timepad.to_list()],
                    "objects": [{k: o[k] for k in fields if k in o} for o in e.get_objects()]}

        # The version's own pages with its real stock; arrows left out (pages turn with the pad's keys).
        native_pages, objects = [], {}
        for page in range(e.inventory_page_count):
            e.inventory_page = page
            e.get_objects = own_objects
            page_objects = [o for o in own_objects() if o.get("type") != "arrow"]
            e.get_objects = lambda page_objects=page_objects: page_objects
            e.render()
            native_pages.append(frame())
            for o in e.registry.features["inventory"].page_objects():
                if o["type"] == "resource":
                    objects[o["id"].removeprefix("inventory_")] = dict(o)
        e.get_objects = own_objects
        missing = [i["id"] for i in manifest if i["id"] not in objects]
        if missing:
            raise ValueError(f"Snapshot is missing stocked items: {missing}")

        # Items in the inventory's own order (the native pages), split into the category page groups.
        category = {i["id"]: i["category"] for i in manifest}
        groups = {}
        for item_id, obj in objects.items():
            group = CATEGORY_STYLE[Category(category[item_id])].page
            groups.setdefault(group, []).append(dict(obj, sampleRepeat=False))
        unknown = set(groups) - {g for tab in TABS.values() for g in tab[3]}
        if unknown or set(groups) - set(GROUPS):
            raise ValueError(f"No tab for category page groups {sorted(unknown or set(groups) - set(GROUPS))}")
        # The version's own pages each hold one group (a group starts a new page): label them too.
        native_groups = []
        for f in native_pages:
            first = next(o for o in f["objects"] if o.get("type") == "resource")
            native_groups.append(CATEGORY_STYLE[Category(category[first["id"].removeprefix("inventory_")])].page)
        for n, (f, group) in enumerate(zip(native_pages, native_groups)):
            f.update(group=group, groupLabel=GROUPS[group][1], groupPage=native_groups[:n].count(group),
                     groupPages=native_groups.count(group))

        def group_pages(fill):
            """[(tab, index in tab, pages in tab, items)], one per page."""
            result = []
            for group in sorted(TABS):
                items = [obj for g in TABS[group][3] for obj in groups.get(g, [])]
                if fill:
                    real = list(items)
                    items += [dict(real[i % len(real)], sampleRepeat=True)
                              for i in range((-len(items)) % PER_PAGE)]
                chunks = [items[i:i + PER_PAGE] for i in range(0, len(items), PER_PAGE)]
                result += [(group, n, len(chunks), chunk) for n, chunk in enumerate(chunks)]
            return result

        def draw_tabs(selected):
            pad = e.dotpad
            left, right = TAB_X[selected] - 5, TAB_X[selected] + 5
            for x in range(pad.width):
                if not left < x < right:
                    pad.set_dot(x, BASE_Y)
            for x in range(left, right + 1):
                pad.set_dot(x, TAB_TOP)
            for y in range(TAB_TOP, BASE_Y + 1):
                pad.set_dot(left, y)
                pad.set_dot(right, y)
            for x, tab in zip(TAB_X, sorted(TABS)):
                e.draw_icon_pattern(x, TAB_Y, SYMBOLS[TABS[tab][2]])

        def draw_items(arranged):
            """Item icons in the chosen frame style (category = exactly the game's renderer)."""
            if frames == "category":
                return
            e.dotpad.clear()
            if frames == "icons12":
                for slot, (symbol, _, _) in enumerate(ICONS12):
                    e.draw_icon_pattern(ITEM_X[slot % 4], ITEM_Y[slot // 4], IconRenderer.PATTERNS[symbol])
                return
            for obj in arranged:
                item = e.registry.items.get(obj["id"].removeprefix("inventory_"))
                frame, symbol = style_of(item)
                rows = IconRenderer.PATTERNS.get(symbol, ()) if symbol else ()
                if frames == "single":
                    frame = Frame.SINGLE
                FRAMES[frame](e.dotpad, obj)
                e.draw_icon_pattern(obj["x"], obj["y"], rows)

        def render_pages(pages):
            out = []
            for number, (group, index, count, chunk) in enumerate(pages):
                items = []
                for slot, source in enumerate(chunk):
                    obj = dict(source)
                    if tabs:
                        obj.update(x=ITEM_X[slot % 4], y=ITEM_Y[slot // 4], width=12, height=10,
                                   hit_width=13, hit_height=9)
                    else:
                        obj.update(x=(9, 23, 37, 51)[slot % 4], y=(5, 15, 25)[slot // 4])
                    items.append(obj)
                # Untabbed: the snapshot's own icon grid, frames and patterns. The grid places objects
                # by id, so each slot gets a unique id while it is arranged (a repeat shares its
                # original's id), and the item id is restored afterwards.
                if tabs:
                    arranged = items
                else:
                    for slot, obj in enumerate(items):
                        obj["id"] = f"{obj['id']}#{slot}"
                    arranged = e.compact_objects(items)
                    for obj in arranged:
                        obj["id"] = obj["id"].rsplit("#", 1)[0]
                e.get_objects = lambda arranged=arranged: arranged
                # Lower panel: the page within the tab (A), else the page of the whole inventory.
                e.inventory_page, e.inventory_page_count = (index, count) if tabs else (number, len(pages))
                e.render()
                if tabs:
                    draw_items(arranged)
                    selected = sorted(TABS).index(group)
                    draw_tabs(selected)
                f = frame()
                for target, source in zip(f["objects"], arranged):
                    target["sampleRepeat"] = source.get("sampleRepeat", False)
                if frames == "icons12":
                    f["objects"] = [{"id": f"icon_{symbol}", "type": "icon", "symbol": symbol, "label": label,
                                     "labelKo": label_ko, "tts": f"{label}.", "sampleRepeat": False,
                                     "x": ITEM_X[slot % 4], "y": ITEM_Y[slot // 4], "width": 12, "height": 10,
                                     "hit_width": 13, "hit_height": 9}
                                    for slot, (symbol, label, label_ko) in enumerate(ICONS12)]
                f.update(group=group, groupLabel=TABS[group][1], groupPage=index, groupPages=count)
                if tabs:
                    f["objects"] += [{"id": f"inventory_tab_{g}", "type": "tab", "group": g,
                                      "label": TABS[g][0], "labelKo": TABS[g][1],
                                      "tts": f"{TABS[g][0]} tab.", "selected": g == group,
                                      "x": x, "y": TAB_Y, "width": 11, "height": 9,
                                      "hit_width": 11, "hit_height": 9}
                                     for x, g in zip(TAB_X, sorted(TABS))]
                out.append(f)
            e.get_objects = own_objects
            return out

        packed = render_pages(group_pages(fill=True))
        # The tabbed layout replaces the branch's unfinished page layout in both views.
        native = render_pages(group_pages(fill=False)) if tabs else native_pages
        if frames == "icons12":
            native = packed   # the same twelve icons on every page: no stock to differ
        repeated = sum(o.get("sampleRepeat", False) for f in packed for o in f["objects"])
        return {"manifest": manifest, "native": native, "packed": packed, "repeated": repeated}


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def run_capture(root, manifest_path=None, tabs=False, frames="category"):
    command = [sys.executable, str(Path(__file__).resolve()), "--capture", str(root)]
    if manifest_path:
        command += ["--manifest", str(manifest_path)]
    if tabs:
        command += ["--tabs", "--frames", frames]
    proc = subprocess.run(command, cwd=root, env={**os.environ, "PYTHONUTF8": "1"},
                          capture_output=True, text=True, encoding="utf-8")
    if proc.returncode:
        raise RuntimeError(proc.stderr)
    return json.loads(proc.stdout.strip().splitlines()[-1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab", default=DEFAULT_LAB)
    parser.add_argument("--old", default=DEFAULT_OLD)
    parser.add_argument("--capture", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--tabs", action="store_true", help="capture in the tabbed layout (icon-lab versions)")
    parser.add_argument("--frames", choices=FRAME_MODES, default="category", help="frame style of the tabbed layout")
    args = parser.parse_args()
    if args.capture:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8")) if args.manifest else None
        print(json.dumps(capture(args.capture, manifest, tabs=args.tabs, frames=args.frames)))
        return
    current = run_capture(ROOT)
    commit = git("rev-parse", "HEAD").decode().strip()
    dirty = bool(git("status", "--porcelain", "--", "engine", "game").strip())
    # Letters A-C keep their meaning from the first version of this comparison (answers are stored by key).
    variants = [{"key": "lab", "letter": "A", "title": "icon-lab 탭 · 분류별 프레임", "ref": args.lab, "tabs": True, "frames": "category"},
                {"key": "current", "letter": "B", "title": "현재 게임 인벤토리", "ref": commit, "tabs": False},
                {"key": "old", "letter": "C", "title": "신 아이콘 · 확대 전 작은 프레임", "ref": args.old, "tabs": False},
                {"key": "lab_single", "letter": "D", "title": "icon-lab 탭 · 단일 프레임", "ref": args.lab, "tabs": True, "frames": "single"},
                {"key": "lab_none", "letter": "E", "title": "icon-lab 탭 · 프레임 없는 기존 아이콘 12종", "ref": args.lab, "tabs": True,
                 "frames": "icons12", "iconsOnly": True}]
    with tempfile.TemporaryDirectory(prefix="inventory-build-") as folder:
        folder = Path(folder)
        manifest_path = folder / "manifest.json"
        manifest_path.write_text(json.dumps(current["manifest"]), encoding="utf-8")
        for variant in variants:
            sha = git("rev-parse", variant["ref"]).decode().strip()
            variant["commit"] = sha + ("+working" if variant["key"] == "current" and dirty else "")
            if variant["key"] == "current":
                result = current
            else:
                root = folder / sha
                if not root.exists():
                    root.mkdir()
                    with tarfile.open(fileobj=io.BytesIO(git("archive", sha, "engine", "game"))) as archive:
                        archive.extractall(root, filter="data")
                result = run_capture(root, manifest_path, tabs=variant["tabs"], frames=variant.get("frames", "category"))
            variant.update({k: result[k] for k in ("native", "packed", "repeated")})
            print(f"{variant['key']}: {sha[:7]}, native {len(result['native'])} pages, "
                  f"packed {len(result['packed'])} pages, {result['repeated']} repeats")
    identical = []
    for i, a in enumerate(variants):
        for b in variants[i + 1:]:
            if all([p["dots"] for p in a[mode]] == [p["dots"] for p in b[mode]] for mode in ("native", "packed")):
                identical.append([a["key"], b["key"]])
    data = {"items": current["manifest"],
            "tabs": [{"tab": t, "label": v[0], "labelKo": v[1], "symbol": v[2], "groups": list(v[3])}
                     for t, v in TABS.items()],
            "variants": variants, "identical": identical}
    OUT.write_text("// Generated by tools/build_inventory.py; do not edit.\nwindow.INVENTORY_DATA = " +
                   json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")


if __name__ == "__main__":
    main()
