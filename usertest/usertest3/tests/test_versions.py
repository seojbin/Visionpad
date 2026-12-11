"""The version library: schema, freezing, the tools, and the kinds it builds. The transform and icon set
kinds are checked on the small library in tests/fixtures/versions (a capture of "home", a transform of it
and three icon sets), which a rebuild must reproduce pin for pin.

    .venv\\Scripts\\python.exe -m unittest discover -s usertest/usertest3/tests -t usertest/usertest3/tests
"""
import contextlib
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
UT3 = HERE.parent
FIXTURES = HERE / "fixtures" / "versions"
sys.path.insert(0, str(UT3.parent / "common"))

from build import library, schema, transforms   # noqa: E402


def tool(name):
    spec = importlib.util.spec_from_file_location(f"ut3_{name}", UT3 / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def grid_of(rows):
    return [[1 if c == "1" else 0 for c in row] for row in rows]


class FixtureLibraryTests(unittest.TestCase):
    """The fixture library is intact, and rebuilding it gives the same pins (captures and icon sets are
    rendered again by their commit's engine, so these run that engine: a few seconds)."""
    @classmethod
    def setUpClass(cls):
        cls.lib = library.Library(FIXTURES)

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(prefix="ut3-test-")
        self.rebuilt = library.Library(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def rebuild(self, group, vid):
        version, frames = self.lib.load(group, vid, frames=True)
        built = self.rebuilt.build(group, vid, version["kind"], version["source"], name=version["name"])
        self.assertEqual(built["commit"], version["commit"])
        self.assertEqual(built["frames_sha256"], version["frames_sha256"], f"{group}/{vid} rebuilt differently")
        return frames

    def test_fixtures_are_intact_with_one_of_each_kind(self):
        kinds = {(v["group"], v["id"]): v["kind"] for v in self.lib.all()}
        self.assertEqual(kinds, {("fixture-display", "base"): "capture", ("fixture-display", "outline-top"): "transform",
                                 ("fixture-icons", "single"): "iconset", ("fixture-icons", "double-side"): "iconset",
                                 ("fixture-icons", "none"): "iconset"})
        for v in self.lib.all():
            self.lib.load(v["group"], v["id"], frames=True)

    def test_a_capture_rebuilds_pin_for_pin(self):
        self.rebuild("fixture-display", "base")

    def test_a_transform_rebuilds_pin_for_pin_and_inherits_the_commit(self):
        shutil.copytree(FIXTURES / "fixture-display" / "base", Path(self.folder.name) / "fixture-display" / "base")
        frames = self.rebuild("fixture-display", "outline-top")
        base = self.lib.load("fixture-display", "base", frames=True)[1]
        page = frames["pages"][0]
        # menu_top: the bottom icon row (29-39) is now rows 0-10, with a double line on rows 12 and 14.
        self.assertEqual(page["dots"][0:11], [row for row in base["pages"][0]["dots"][29:40]])
        self.assertEqual((page["dots"][12], page["dots"][14]), ("1" * 60, "1" * 60))

    def test_icon_sets_rebuild_pin_for_pin_with_their_frames(self):
        for vid, sides in (("single", (0, 12)), ("double-side", (0, 1, 11, 12)), ("none", ())):
            with self.subTest(version=vid):
                frames = self.rebuild("fixture-icons", vid)
                self.assertEqual([s["name"] for s in frames["symbols"]], ["seed", "crop", "fish", "mineral"])
                for cell in frames["cells"]:
                    raised = {x for x in range(13) if all(row[x] == "1" for row in cell)}
                    self.assertEqual(raised, set(sides))
                    self.assertEqual(cell[0] == "1" * 13, bool(sides))
                self.assertEqual(len(frames["slots"]), 12)


class SettingsTests(unittest.TestCase):
    """capture --setting PATH=VALUE: stored as source.settings and applied to that commit's game.json."""
    PAGE = "inventory, every item owned: Food page 1"

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(prefix="ut3-test-")
        self.lib = library.Library(self.folder.name)
        self.commit = library.Library(FIXTURES).load("fixture-display", "base")["commit"]

    def tearDown(self):
        self.folder.cleanup()

    def test_values_are_json_when_they_parse_and_text_otherwise(self):
        build = tool("build")
        self.assertEqual(build.settings_of(["a.b=2", "a.c=true", "a.d=lattice", 'a.e="7"', "a.f=[1, 2]", "a.g=x=y"]),
                         {"a.b": 2, "a.c": True, "a.d": "lattice", "a.e": "7", "a.f": [1, 2], "a.g": "x=y"})
        for bad in ("lattice", "=lattice"):
            with self.subTest(bad=bad), self.assertRaises(SystemExit):
                build.settings_of([bad])

    def test_only_captures_take_settings_and_the_paths_are_checked(self):
        build = tool("build")
        with self.assertRaisesRegex(SystemExit, "captures only"):
            build.main(["--versions", self.folder.name, "--group", "g", "--id", "t", "--kind", "transform",
                        "--from", "g/x", "--transform", "menu_top", "--setting", "a.b=1"])
        version = {"id": "v", "group": "g", "name": "v", "description": "", "kind": "capture", "build_options": {},
                   "created": "", "status": "candidate", "commit": "0" * 40, "frames_sha256": "",
                   "source": {"branch": "", "commit": "0" * 40, "page": "home", "settings": {"a b": 1}}}
        with self.assertRaisesRegex(schema.VersionError, "settings"):
            schema.check(version)

    def test_the_request_carries_settings_only_when_there_are_some(self):
        from unittest import mock
        page = {"name": "p", "dots": ["0" * 60] * 40, "objects": []}
        with mock.patch.object(library.snapshot, "render", return_value={"pages": [page]}) as render:
            self.lib.build("g", "plain", "capture", {"branch": "", "commit": "HEAD", "page": "home"})
            self.lib.build("g", "set", "capture", {"branch": "", "commit": "HEAD", "page": "home",
                                                   "settings": {"interaction.inventory.frame_style": "none"}})
        self.assertEqual(render.call_args_list[0].args[1], {"kind": "capture", "page": ["home"], "prepare": []})
        self.assertEqual(render.call_args_list[1].args[1]["settings"], {"interaction.inventory.frame_style": "none"})
        self.assertNotIn("settings", self.lib.load("g", "plain")["source"])

    def test_a_setting_changes_the_captured_pins(self):
        build = tool("build")
        for vid, style in (("single", "single"), ("lattice", "lattice")):
            with contextlib.redirect_stdout(io.StringIO()):
                build.main(["--versions", self.folder.name, "--group", "frames", "--id", vid, "--kind", "capture",
                            "--commit", self.commit, "--page", self.PAGE,
                            "--setting", f"interaction.inventory.frame_style={style}"])
        single, single_frames = self.lib.load("frames", "single", frames=True)
        lattice, lattice_frames = self.lib.load("frames", "lattice", frames=True)
        self.assertEqual(lattice["source"]["settings"], {"interaction.inventory.frame_style": "lattice"})
        self.assertNotEqual(single_frames["pages"][0]["dots"], lattice_frames["pages"][0]["dots"])
        self.assertEqual([o.get("label") for o in single_frames["pages"][0]["objects"]],
                         [o.get("label") for o in lattice_frames["pages"][0]["objects"]])

    def test_an_unknown_setting_stops_the_build(self):
        with self.assertRaisesRegex(ValueError, "unknown setting 'interaction.inventory.no_such'"):
            self.lib.build("frames", "x", "capture", {"branch": "", "commit": self.commit, "page": self.PAGE,
                                                      "settings": {"interaction.inventory.no_such": 1}})
        self.assertFalse(self.lib.exists("frames", "x"))


class TransformTests(unittest.TestCase):
    """The pin transforms on a small drawn page."""
    def page(self):
        rows = ["0" * 60 for _ in range(40)]
        engraved = ["0000000", "0111110", "0101010", "0111110", "0000000"]     # a 5 x 3 block, one engraved pin
        for dy, r in enumerate(engraved):
            rows[2 + dy] = "0" * 10 + r + "0" * 43
        rows[35] = "0" * 5 + "1" * 3 + "0" * 52                                # a mark in the menu row
        objects = [{"id": "chest", "x": 13, "y": 4, "width": 5, "height": 3, "filled_by_design": True},
                   {"id": "menu", "x": 6, "y": 35, "width": 3, "height": 1, "grid_slot": [2, 0]}]
        return {"name": "p", "dots": rows, "objects": objects}

    def test_outline_furniture_turns_an_engraved_block_inside_out(self):
        page = transforms.apply(["outline_furniture"], self.page())
        self.assertEqual([r[10:17] for r in page["dots"][2:7]],
                         ["0000000", "0111110", "0110110", "0111110", "0000000"])   # raised inside lowered, engraved raised
        self.assertEqual(page["dots"][35], self.page()["dots"][35])                 # an icon slot is left alone

    def test_outline_furniture_needs_engraved_furniture(self):
        page = self.page()
        page["objects"] = [o for o in page["objects"] if not o.get("filled_by_design")]
        with self.assertRaisesRegex(ValueError, "no engraved furniture"):
            transforms.apply(["outline_furniture"], page)

    def test_menu_top_moves_the_menu_up_and_the_scene_down(self):
        page = transforms.apply(["menu_top"], self.page())
        self.assertEqual(page["dots"][6], self.page()["dots"][35])                  # menu row 29 -> 0
        self.assertEqual(page["dots"][19], self.page()["dots"][3])                  # scene shifted 16 down
        self.assertEqual((page["dots"][12], page["dots"][14]), ("1" * 60, "1" * 60))
        self.assertEqual([o["y"] for o in page["objects"]], [20, 6])


class LibraryRuleTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(prefix="ut3-test-")
        self.lib = library.Library(self.folder.name)
        # A capture without rendering: a stand-in for the snapshot keeps these tests fast.
        self.page = {"name": "p", "dots": ["0" * 60] * 40, "objects": []}

    def tearDown(self):
        self.folder.cleanup()

    def fake_capture(self, group="g", vid="v1"):
        from unittest import mock
        with mock.patch.object(library.snapshot, "render", return_value={"pages": [self.page]}):
            return self.lib.build(group, vid, "capture", {"branch": "", "commit": "HEAD", "page": "home"})

    def test_refuses_to_overwrite_an_id(self):
        self.fake_capture()
        with self.assertRaisesRegex(schema.VersionError, "exists"):
            self.fake_capture()

    def test_stores_the_full_commit_hash(self):
        version = self.fake_capture()
        self.assertRegex(version["source"]["commit"], r"^[0-9a-f]{40}$")
        self.assertEqual(version["commit"], version["source"]["commit"])

    def test_frames_are_frozen(self):
        self.fake_capture()
        path = Path(self.folder.name) / "g" / "v1" / "frames.json"
        path.write_text(path.read_text(encoding="utf-8").replace('"p"', '"q"'), encoding="utf-8")
        with self.assertRaisesRegex(schema.VersionError, "frozen"):
            self.lib.load("g", "v1", frames=True)

    def test_converted_line_endings_are_not_an_edit(self):
        # A checkout with core.autocrlf may turn LF into CRLF; that is not a change to the pins.
        self.fake_capture()
        path = Path(self.folder.name) / "g" / "v1" / "frames.json"
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        self.lib.load("g", "v1", frames=True)

    def test_status_is_the_only_change(self):
        self.fake_capture()
        self.assertEqual(self.lib.set_status("g", "v1", "chosen")["status"], "chosen")
        self.lib.load("g", "v1", frames=True)       # still intact
        with self.assertRaises(schema.VersionError):
            self.lib.set_status("g", "v1", "deleted")

    def test_live_is_reserved_not_built(self):
        self.assertIn("live", schema.KINDS)
        with self.assertRaisesRegex(schema.VersionError, "reserved"):
            self.lib.build("g", "live1", "live", {})

    def test_ids_and_groups_are_safe_folder_names(self):
        for bad in ("A", "../x", "a b", ""):
            with self.subTest(bad=bad), self.assertRaises(schema.VersionError):
                self.lib.folder("g", bad)

    def test_transform_of_an_iconset_is_refused(self):
        from unittest import mock
        with mock.patch.object(library.snapshot, "render", return_value={"pages": [self.page], "cells": [], "symbols": [], "slots": []}):
            self.lib.build("g", "icons", "iconset", {"commit": "HEAD", "symbols": [{"name": "seed"}], "frame": "single"})
        with self.assertRaisesRegex(schema.VersionError, "page versions"):
            self.lib.build("g", "t", "transform", {"from": "g/icons", "transforms": ["menu_top"]})

    def test_unknown_transform_is_refused(self):
        with self.assertRaisesRegex(ValueError, "unknown transforms"):
            transforms.apply(["mirror"], self.page)

    def test_capture_branch_must_contain_the_commit(self):
        from build import snapshot
        main = snapshot.full_hash("HEAD")
        self.assertTrue(snapshot.branch_contains("HEAD", main))
        with self.assertRaises(ValueError):
            snapshot.branch_contains("ut3/no-such/branch", main)

    def test_tools_build_list_and_status(self):
        from unittest import mock
        build, listing, status = tool("build"), tool("list"), tool("status")
        with mock.patch.object(library.snapshot, "render", return_value={"pages": [self.page]}), \
                contextlib.redirect_stdout(io.StringIO()) as printed:
            build.main(["--versions", self.folder.name, "--group", "map", "--id", "m1", "--kind", "capture",
                        "--commit", "HEAD", "--page", "town", "--name", "지도 1"])
        self.assertIn("built map/m1", printed.getvalue())
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            build.main(["--versions", self.folder.name, "--group", "map", "--id", "m1", "--kind", "capture",
                        "--commit", "HEAD", "--page", "town"])
        with contextlib.redirect_stdout(io.StringIO()):
            status.main(["--versions", self.folder.name, "map/m1", "archived"])
        lines = listing.lines(self.lib)
        self.assertEqual(lines[0], "map")
        self.assertIn("archived", lines[1])
        self.assertTrue((Path(self.folder.name) / "index.js").exists())


class CommittedLibraryTests(unittest.TestCase):
    """The versions committed in usertest3/versions are intact and the page's config names only them."""
    def test_committed_versions_are_intact_and_indexed(self):
        lib = library.Library(UT3 / "versions")
        versions = lib.all()
        for v in versions:
            lib.load(v["group"], v["id"], frames=True)      # raises if frames.json was edited
        text = (UT3 / "versions" / "index.js").read_text(encoding="utf-8")
        entries = json.loads(text[text.index("=") + 1:text.rstrip().rindex(";")])
        self.assertEqual(sorted((e["group"], e["id"]) for e in entries), sorted((v["group"], v["id"]) for v in versions))


if __name__ == "__main__":
    unittest.main()
