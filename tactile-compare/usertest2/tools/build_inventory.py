"""Capture three real inventories without changing the game or its save files.

Run from the repository root with .venv/Scripts/python.exe. Git snapshots run in
separate processes. Both original pagination and a matched, fully occupied set
are exported: 55 real items + repeated real items to complete the final page.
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


def capture(root, manifest=None):
    sys.path.insert(0, str(root))
    from engine.config import load_config
    from engine.core.engine import GameEngine
    with tempfile.TemporaryDirectory(prefix="inventory-saves-") as saves:
        e = GameEngine(load_config("game"), save_dir=saves)
        e.inventory_items_per_page = 12
        if manifest is None:
            manifest = [{"id": i.id, "label": i.label, "path": list(i.store.path),
                         "count": 20, "category": str(i.category)} for i in e.registry.items.all()]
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

        def frame():
            fields = ("id", "type", "label", "tts", "description", "count", "resource_kind",
                      "action", "direction", "x", "y", "width", "height", "hit_width", "hit_height")
            return {"dots": ["".join("1" if v else "0" for v in row) for row in e.dotpad.to_list()],
                    "timeDots": ["".join("1" if v else "0" for v in row) for row in e.timepad.to_list()],
                    "objects": [{k: o[k] for k in fields if k in o} for o in e.get_objects()]}

        native, objects = [], {}
        for page in range(e.inventory_page_count):
            e.inventory_page = page
            e.render()
            native.append(frame())
            for o in e.registry.features["inventory"].page_objects():
                if o["type"] == "resource":
                    objects[o["id"].removeprefix("inventory_")] = dict(o)
        missing = [i["id"] for i in manifest if i["id"] not in objects]
        if missing:
            raise ValueError(f"Snapshot is missing stocked items: {missing}")

        # Same real items, order and quantity in all three layouts. Repetitions are
        # explicitly identified in the export; never invented item definitions.
        ordered = [dict(objects[i["id"]]) for i in manifest]
        for i, obj in enumerate(ordered):
            obj["sampleRepeat"] = False
        repeat = (-len(ordered)) % 12
        ordered += [dict(ordered[i], sampleRepeat=True) for i in range(repeat)]
        packed = []
        for index in range(0, len(ordered), 12):
            page = index // 12
            items = []
            for slot, source in enumerate(ordered[index:index + 12]):
                obj = dict(source)
                obj.update(x=(9, 23, 37, 51)[slot % 4], y=(5, 15, 25)[slot // 4])
                items.append(obj)
            for delta, x, direction in ((-1, 9, "left"), (1, 51, "right")):
                if 0 <= page + delta < len(ordered) // 12:
                    items.append(dict(id=f"inventory_page_{direction}", type="arrow", x=x, y=35,
                                      direction=direction, size=2, hit_width=11, hit_height=7,
                                      label="Previous page" if delta < 0 else "Next page",
                                      action=f"inventory_page:{delta}"))
            # Keep the snapshot's own layout, frames, patterns and arrow renderer.
            arranged = e.compact_objects(items)
            e.get_objects = lambda arranged=arranged: arranged
            e.inventory_page, e.inventory_page_count = page, len(ordered) // 12
            e.render()
            f = frame()
            for target, source in zip(f["objects"], arranged):
                target["sampleRepeat"] = source.get("sampleRepeat", False)
            packed.append(f)
        return {"manifest": manifest, "native": native, "packed": packed, "repeated": repeat}


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def run_capture(root, manifest_path=None):
    command = [sys.executable, str(Path(__file__).resolve()), "--capture", str(root)]
    if manifest_path:
        command += ["--manifest", str(manifest_path)]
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
    args = parser.parse_args()
    if args.capture:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8")) if args.manifest else None
        print(json.dumps(capture(args.capture, manifest)))
        return
    current = run_capture(ROOT)
    commit = git("rev-parse", "HEAD").decode().strip()
    dirty = bool(git("status", "--porcelain", "--", "engine", "game").strip())
    variants = [{"key": "lab", "letter": "A", "title": "icon-lab 인벤토리", "ref": args.lab},
                {"key": "current", "letter": "B", "title": "현재 게임 인벤토리", "ref": commit},
                {"key": "old", "letter": "C", "title": "신 아이콘 · 확대 전 작은 프레임", "ref": args.old}]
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
                root = folder / variant["key"]
                root.mkdir()
                with tarfile.open(fileobj=io.BytesIO(git("archive", sha, "engine", "game"))) as archive:
                    archive.extractall(root, filter="data")
                result = run_capture(root, manifest_path)
            variant.update({k: result[k] for k in ("native", "packed", "repeated")})
            print(f"{variant['key']}: {sha[:7]}, native {len(result['native'])} pages, packed {len(result['packed'])} pages")
    identical = []
    for i, a in enumerate(variants):
        for b in variants[i + 1:]:
            if all([p["dots"] for p in a[mode]] == [p["dots"] for p in b[mode]] for mode in ("native", "packed")):
                identical.append([a["key"], b["key"]])
    data = {"items": current["manifest"], "variants": variants, "identical": identical}
    OUT.write_text("// Generated by tools/build_inventory.py; do not edit.\nwindow.INVENTORY_DATA = " +
                   json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")


if __name__ == "__main__":
    main()
