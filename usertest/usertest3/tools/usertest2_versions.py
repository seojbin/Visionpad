"""User test 2's display versions A-D and icon frames, as version-library versions.

    .venv\\Scripts\\python.exe usertest\\usertest3\\tools\\usertest2_versions.py

Builds (skipping ids that exist):
    display-village, display-home   bottom-engraved (capture of the "village" / "home" scenario at COMMIT, with
                                    usertest2's cat and flowering plant), bottom-outline, top-engraved,
                                    top-outline (transforms of it, as usertest2's B, C, D)
    icons                           narrow (double_side frame, usertest2's TALL and SMALL drawings), big
                                    (single frame), frameless (none): iconsets of usertest2's 12 symbols

COMMIT is the engine usertest2/data/test2.js was built from: it records "56acdce+" (uncommitted changes),
which were committed as 42e3fa6; that commit reproduces every display and icon pin of test2.js
(usertest3/tests/test_versions.py checks it). The 12 symbols, their labels and the narrow-frame drawings
are read from usertest2/tools/build_test2.py without importing it.
"""
import ast
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD_TEST2 = HERE.parents[1] / "usertest2" / "tools" / "build_test2.py"
sys.path.insert(0, str(HERE.parents[1] / "common"))

from build import library   # noqa: E402

COMMIT = "42e3fa6"
SCENES = {"display-village": ("village", "마을"), "display-home": ("home", "집")}
DISPLAY = [  # id, name, transforms of bottom-engraved (usertest2's A-D)
    ("bottom-engraved", "메뉴 하단 · 가구 음각", None),
    ("bottom-outline", "메뉴 하단 · 가구 외곽선", ["outline_furniture"]),
    ("top-engraved", "메뉴 상단 · 가구 음각", ["menu_top"]),
    ("top-outline", "메뉴 상단 · 가구 외곽선", ["outline_furniture", "menu_top"]),
]
ICONSETS = [  # id, name, frame, use the narrow drawings
    ("narrow", "세로 이중선 프레임", "double_side", True),
    ("big", "큰 프레임 · 큰 아이콘", "single", False),
    ("frameless", "프레임 없음 · 큰 아이콘", "none", False),
]


def build_test2_constants():
    """ICONS, TALL, SMALL from usertest2/tools/build_test2.py (literal assignments, read with ast)."""
    found = {}
    for node in ast.parse(BUILD_TEST2.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and getattr(node.targets[0], "id", None) in ("ICONS", "TALL", "SMALL"):
            found[node.targets[0].id] = ast.literal_eval(node.value)
    return found["ICONS"], found["TALL"], found["SMALL"]


def symbols(narrow):
    """usertest2's 12 symbols; in the narrow frame its own drawings (TALL first, then SMALL: the game's
    symbols at COMMIT that are 7 wide or less keep their drawing, the wider flat ones are in SMALL)."""
    icons, tall, small = build_test2_constants()
    out = []
    for name, label in icons:
        entry = {"name": name, "label": label}
        if narrow and (name in tall or name in small):
            entry["rows"] = list(tall.get(name) or small[name])
        out.append(entry)
    return out


def build_all(lib, commit=COMMIT, out=print):
    built = []

    def make(group, vid, kind, source, name, description=""):
        if lib.exists(group, vid):
            out(f"exists: {group}/{vid}")
            return
        lib.build(group, vid, kind, source, name=name, description=description,
                  build_options={"from": "usertest2"})
        built.append(f"{group}/{vid}")
        out(f"built {group}/{vid}")
    for group, (scenario, title) in SCENES.items():
        for vid, name, steps in DISPLAY:
            if steps is None:
                make(group, vid, "capture", {"branch": "", "commit": commit, "page": scenario,
                                             "prepare": ["adopt_cat", "houseplant_flower"]}, name,
                     f"{title}: the game's screen (usertest2 A)")
            else:
                make(group, vid, "transform", {"from": f"{group}/bottom-engraved", "transforms": steps}, name)
    for vid, name, frame, narrow in ICONSETS:
        make("icons", vid, "iconset", {"commit": commit, "symbols": symbols(narrow), "frame": frame}, name)
    return built


def main():
    lib = library.Library(HERE.parent / "versions")
    build_all(lib)
    lib.write_index()


if __name__ == "__main__":
    main()
