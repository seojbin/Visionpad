"""version.json: the fields every version has, its kinds and statuses, and their checks.

    {id, group, name, description, kind, source, build_options, created, status, commit, frames_sha256}

kind     capture    source = {branch, commit, page, prepare?, settings?}: pages rendered by that
                    commit's engine (page: a tactile_audit scenario name, or a list of them for several
                    pages; settings: {"interaction.inventory.frame_style": "lattice", ...}, game.json
                    values replaced before the engine starts)
         transform  source = {from: "<group>/<id>", transforms: [...]}: pin transforms of another version
         iconset    source = {commit, symbols: [...], frame: single|double_side|none}: symbols in the
                    game's slots, for the kinds test
         live       reserved: a pinned, playable engine. Not implemented; the build refuses it.
status   candidate (default, offered in a session), chosen, archived

`commit` is the full engine commit the pins come from (a transform inherits its source's), so every
answer can name it. `frames_sha256` freezes frames.json: a version is never rebuilt, only its status
changes.
"""
import re

KINDS = ("capture", "transform", "iconset", "live")
BUILDABLE = ("capture", "transform", "iconset")
STATUSES = ("candidate", "chosen", "archived")
FRAMES = ("single", "double_side", "none")
FIELDS = ("id", "group", "name", "description", "kind", "source", "build_options", "created", "status",
          "commit", "frames_sha256")
NAME = re.compile(r"[a-z0-9][a-z0-9_-]*\Z")
FULL_HASH = re.compile(r"[0-9a-f]{40}\Z")
SETTING = re.compile(r"[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)*\Z")


class VersionError(ValueError):
    pass


def check_name(kind, value):
    if not isinstance(value, str) or not NAME.match(value):
        raise VersionError(f"{kind} {value!r}: lower-case letters, digits, '-' and '_' only")
    return value


def check(version):
    """Raise VersionError unless `version` is a complete, consistent version.json."""
    missing = [f for f in FIELDS if f not in version]
    if missing:
        raise VersionError(f"missing fields: {', '.join(missing)}")
    check_name("group", version["group"])
    check_name("id", version["id"])
    kind, source = version["kind"], version["source"]
    if kind not in KINDS:
        raise VersionError(f"kind must be one of {KINDS}")
    if version["status"] not in STATUSES:
        raise VersionError(f"status must be one of {STATUSES}")
    if not FULL_HASH.match(version["commit"] or ""):
        raise VersionError("commit must be a full 40-character hash")
    if not isinstance(source, dict):
        raise VersionError("source must be an object")
    if kind == "capture":
        if not FULL_HASH.match(source.get("commit") or ""):
            raise VersionError("capture source.commit must be a full hash")
        pages = source.get("page")
        if not (isinstance(pages, str) and pages) and not (isinstance(pages, list) and pages and all(isinstance(p, str) for p in pages)):
            raise VersionError("capture source.page must be a tactile_audit scenario name or a list of them")
        settings = source.get("settings", {})
        if not isinstance(settings, dict) or not all(isinstance(k, str) and SETTING.match(k) for k in settings):
            raise VersionError("capture source.settings must be {dotted.path: value}, e.g. {\"interaction.inventory.frame_style\": \"lattice\"}")
    elif kind == "transform":
        if not re.match(r"[a-z0-9_-]+/[a-z0-9_-]+\Z", source.get("from") or ""):
            raise VersionError("transform source.from must be <group>/<id>")
        if not isinstance(source.get("transforms"), list) or not source["transforms"]:
            raise VersionError("transform source.transforms must be a non-empty list")
    elif kind == "iconset":
        if not FULL_HASH.match(source.get("commit") or ""):
            raise VersionError("iconset source.commit must be a full hash")
        if source.get("frame") not in FRAMES:
            raise VersionError(f"iconset source.frame must be one of {FRAMES}")
        symbols = source.get("symbols")
        if not isinstance(symbols, list) or not symbols:
            raise VersionError("iconset source.symbols must be a non-empty list")
        for s in symbols:
            if not isinstance(s, dict) or not isinstance(s.get("name"), str):
                raise VersionError("each iconset symbol is {name, label?, rows?}")
    return version


def pages_of(source):
    """A capture's scenario names as a list."""
    page = source["page"]
    return [page] if isinstance(page, str) else list(page)
