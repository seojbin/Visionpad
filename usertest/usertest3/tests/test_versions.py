"""The version library: schema, freezing, the tools, and the proof that it is general - user test 2's
display versions A-D and icon frames, rebuilt as capture / transform / iconset versions, give exactly the
pins in usertest2/data/test2.js.

    .venv\\Scripts\\python.exe -m unittest discover -s usertest/usertest3/tests -t usertest/usertest3/tests
"""
import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
UT3 = HERE.parent
TEST2 = UT3.parent / "usertest2" / "data" / "test2.js"
sys.path.insert(0, str(UT3.parent / "common"))

from build import library, schema, transforms   # noqa: E402


def tool(name):
    spec = importlib.util.spec_from_file_location(f"ut3_{name}", UT3 / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test2_data():
    text = TEST2.read_text(encoding="utf-8")
    return json.loads(text[text.index("=") + 1:text.rstrip().rindex(";")])


KEEP = ("id", "type", "label", "x", "y", "width", "height", "hit_width", "hit_height")


def kept(objects):
    return [{k: o[k] for k in KEEP if k in o} for o in objects]


class Usertest2RebuildTests(unittest.TestCase):
    """Built once for the class: 8 display and 3 icon set versions at usertest2's commit."""
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory(prefix="ut3-test-")
        cls.lib = library.Library(cls.folder.name)
        cls.built = tool("usertest2_versions").build_all(cls.lib, out=lambda line: None)
        cls.data = test2_data()

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def frames(self, group, vid):
        return self.lib.load(group, vid, frames=True)

    def test_builds_every_version_once_with_its_kind(self):
        self.assertEqual(len(self.built), 11)
        kinds = {(v["group"], v["id"]): v["kind"] for v in self.lib.all()}
        self.assertEqual(kinds[("display-home", "bottom-engraved")], "capture")
        self.assertEqual(kinds[("display-home", "top-outline")], "transform")
        self.assertEqual(kinds[("icons", "narrow")], "iconset")

    def test_display_versions_a_to_d_match_test2_pin_for_pin(self):
        scenes = {"display-village": "town", "display-home": "home"}
        ids = {"bottom-engraved": "bottom_engraved", "bottom-outline": "bottom_outline",
               "top-engraved": "top_engraved", "top-outline": "top_outline"}
        for group, scene in scenes.items():
            for vid, key in ids.items():
                with self.subTest(group=group, version=vid):
                    version, frames = self.frames(group, vid)
                    expected = self.data["display"][scene][key]
                    self.assertEqual(len(frames["pages"]), 1)
                    self.assertEqual(frames["pages"][0]["dots"], expected["dots"])
                    self.assertEqual(kept(frames["pages"][0]["objects"]), expected["objects"])

    def test_icon_frames_match_test2_pin_for_pin(self):
        for vid in ("narrow", "big", "frameless"):
            with self.subTest(version=vid):
                _, frames = self.frames("icons", vid)
                expected = self.data["icons"][vid]
                self.assertEqual(frames["pages"][0]["dots"], expected["dots"])
                self.assertEqual(frames["cells"], expected["cells"])
                self.assertEqual(frames["pages"][0]["objects"], expected["objects"])
                self.assertEqual([s["name"] for s in frames["symbols"]], [m["symbol"] for m in self.data["iconMeanings"]])
                self.assertEqual([(s["x"], s["y"]) for s in frames["slots"]], [(o["x"], o["y"]) for o in expected["objects"]])

    def test_every_version_names_the_full_commit_its_pins_come_from(self):
        for v in self.lib.all():
            with self.subTest(version=f"{v['group']}/{v['id']}"):
                self.assertRegex(v["commit"], r"^42e3fa6[0-9a-f]{33}$")
                if v["kind"] != "transform":
                    self.assertEqual(v["source"]["commit"], v["commit"])

    def test_index_lists_every_version_with_its_frames(self):
        path = self.lib.write_index()
        text = path.read_text(encoding="utf-8")
        entries = json.loads(text[text.index("=") + 1:text.rstrip().rindex(";")])
        self.assertEqual(len(entries), 11)
        self.assertTrue(all(e["frames"]["pages"] for e in entries))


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
