"""The version library: versions/<group>/<id>/version.json + frames.json, and the browser index.

build() makes one version and refuses an id that exists; set_status() is the only change a built
version allows. write_index() writes versions/index.js, which the test page loads (every version's
metadata and frames), and is called after every change.
"""
import datetime
import hashlib
import json
from pathlib import Path

from . import schema, snapshot, transforms


def dumps(data):
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


def digest(raw):
    """sha256 of frames.json with line endings normalized, so a checkout that converts them (git
    core.autocrlf) still matches; versions/.gitattributes keeps the files byte for byte as well."""
    return hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()


class Library:
    def __init__(self, root):
        self.root = Path(root)          # the versions/ folder

    def folder(self, group, vid):
        return self.root / schema.check_name("group", group) / schema.check_name("id", vid)

    def exists(self, group, vid):
        return (self.folder(group, vid) / "version.json").exists()

    def load(self, group, vid, frames=False):
        folder = self.folder(group, vid)
        path = folder / "version.json"
        if not path.exists():
            raise schema.VersionError(f"no version {group}/{vid}")
        version = schema.check(json.loads(path.read_text(encoding="utf-8")))
        if frames:
            raw = (folder / "frames.json").read_bytes()
            if digest(raw) != version["frames_sha256"]:
                raise schema.VersionError(f"{group}/{vid}: frames.json changed after it was built (versions are frozen)")
            return version, json.loads(raw.decode("utf-8"))
        return version

    def all(self):
        """Every version, sorted by group then creation time then id."""
        found = []
        for path in sorted(self.root.glob("*/*/version.json")):
            found.append(self.load(path.parent.parent.name, path.parent.name))
        return sorted(found, key=lambda v: (v["group"], v["created"], v["id"]))

    # ---- building ----

    def frames_for(self, kind, source):
        """(frames, commit) for a source; source values are already checked and use full hashes."""
        if kind == "capture":
            request = {"kind": "capture", "page": schema.pages_of(source), "prepare": source.get("prepare", [])}
            if source.get("settings"):
                request["settings"] = source["settings"]
            return snapshot.render(source["commit"], request), source["commit"]
        if kind == "transform":
            group, vid = source["from"].split("/")
            base, frames = self.load(group, vid, frames=True)
            if base["kind"] not in ("capture", "transform"):
                raise schema.VersionError(f"{source['from']} is a {base['kind']}; transforms apply to page versions")
            pages = [transforms.apply(source["transforms"], page) for page in frames["pages"]]
            return {**frames, "pages": pages}, base["commit"]
        if kind == "iconset":
            return snapshot.render(source["commit"], {"kind": "iconset", "symbols": source["symbols"],
                                                      "frame": source["frame"]}), source["commit"]
        if kind == "live":
            raise schema.VersionError("kind 'live' (a pinned, playable engine) is reserved and not implemented yet")
        raise schema.VersionError(f"unknown kind {kind!r}")

    def build(self, group, vid, kind, source, name="", description="", build_options=None, status="candidate"):
        if self.exists(group, vid):
            raise schema.VersionError(f"{group}/{vid} exists; versions are frozen, choose a new id")
        source = dict(source)
        if kind in ("capture", "iconset"):
            source["commit"] = snapshot.full_hash(source["commit"])
        if kind == "capture" and source.get("branch") and not snapshot.branch_contains(source["branch"], source["commit"]):
            raise schema.VersionError(f"commit {source['commit'][:12]} is not on branch {source['branch']}")
        frames, commit = self.frames_for(kind, source)
        raw = dumps(frames).encode("utf-8")
        version = {"id": vid, "group": group, "name": name or vid, "description": description, "kind": kind,
                   "source": source, "build_options": build_options or {},
                   "created": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                   "status": status, "commit": commit, "frames_sha256": digest(raw)}
        schema.check(version)
        folder = self.folder(group, vid)
        folder.mkdir(parents=True)
        (folder / "frames.json").write_bytes(raw)
        (folder / "version.json").write_bytes(dumps(version).encode("utf-8"))
        return version

    def set_status(self, group, vid, status):
        if status not in schema.STATUSES:
            raise schema.VersionError(f"status must be one of {schema.STATUSES}")
        version = self.load(group, vid)
        version["status"] = status
        (self.folder(group, vid) / "version.json").write_bytes(dumps(version).encode("utf-8"))
        return version

    # ---- browser index ----

    def write_index(self, path=None):
        """versions/index.js: window.UT3_VERSIONS = [{...version.json, frames}], for the test page."""
        entries = []
        for v in self.all():
            _, frames = self.load(v["group"], v["id"], frames=True)
            entries.append({**v, "frames": frames})
        path = Path(path or self.root / "index.js")
        path.write_bytes(("// Generated by usertest3/tools (build.py, status.py). Do not edit by hand.\n"
                          "window.UT3_VERSIONS = " + json.dumps(entries, ensure_ascii=False, separators=(",", ":")) + ";\n").encode("utf-8"))
        return path
