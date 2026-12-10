"""Build one version into usertest3/versions/<group>/<id>/ (version.json + frames.json), then the index.

    .venv\\Scripts\\python.exe usertest\\usertest3\\tools\\build.py --group display-home --id A --kind capture \\
        --commit 42e3fa6 --page home --prepare adopt_cat --prepare houseplant_flower --name "메뉴 하단 · 가구 음각"
    ... --kind transform --from display-home/A --transform outline_furniture --transform menu_top
    ... --kind iconset --commit <rev> --symbols seed,crop,fish --frame single
    ... --kind iconset --commit <rev> --symbols-file my_symbols.json --frame double_side

capture    --commit (any rev, stored as the full hash), --page (tactile_audit scenario; repeat for several
           pages), optional --branch (checked: the commit must be on it; versions in development live
           on ut3/<group>/<id>) and --prepare steps (common/build/runner.py PREPARE)
transform  --from <group>/<id>, --transform in order (common/build/transforms.py)
iconset    --commit, --frame single|double_side|none, --symbols names, or --symbols-file: a JSON list of
           {name, label?, rows?} (rows: a drawing of its own instead of the commit's symbol)

An existing id is never overwritten. Pins come from the named commit's own engine, run in a temporary
snapshot; the working tree and the game's saves are not touched.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSIONS = HERE.parent / "versions"
sys.path.insert(0, str(HERE.parents[1] / "common"))

from build import library, schema   # noqa: E402  (usertest/common/build)


def parse(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--group", required=True)
    p.add_argument("--id", required=True)
    p.add_argument("--kind", required=True, choices=schema.KINDS)
    p.add_argument("--name", default="")
    p.add_argument("--description", default="")
    p.add_argument("--status", default="candidate", choices=schema.STATUSES)
    p.add_argument("--commit")
    p.add_argument("--branch")
    p.add_argument("--page", action="append")
    p.add_argument("--prepare", action="append", default=[])
    p.add_argument("--from", dest="source_from")
    p.add_argument("--transform", action="append")
    p.add_argument("--symbols")
    p.add_argument("--symbols-file")
    p.add_argument("--frame", choices=schema.FRAMES)
    p.add_argument("--versions", default=str(VERSIONS), help=argparse.SUPPRESS)
    return p.parse_args(argv)


def source_of(args):
    if args.kind == "capture":
        if not args.commit or not args.page:
            raise SystemExit("capture needs --commit and --page")
        source = {"branch": args.branch or "", "commit": args.commit,
                  "page": args.page[0] if len(args.page) == 1 else args.page}
        if args.prepare:
            source["prepare"] = args.prepare
        return source
    if args.kind == "transform":
        if not args.source_from or not args.transform:
            raise SystemExit("transform needs --from and --transform")
        return {"from": args.source_from, "transforms": args.transform}
    if args.kind == "iconset":
        if not args.commit or not args.frame or not (args.symbols or args.symbols_file):
            raise SystemExit("iconset needs --commit, --frame and --symbols or --symbols-file")
        if args.symbols_file:
            symbols = json.loads(Path(args.symbols_file).read_text(encoding="utf-8"))
        else:
            symbols = [{"name": s.strip()} for s in args.symbols.split(",") if s.strip()]
        return {"commit": args.commit, "symbols": symbols, "frame": args.frame}
    return {}


def main(argv=None):
    args = parse(argv)
    lib = library.Library(args.versions)
    try:
        version = lib.build(args.group, args.id, args.kind, source_of(args), name=args.name,
                            description=args.description, status=args.status,
                            build_options={k: v for k, v in (("prepare", args.prepare),) if v})
    except (schema.VersionError, ValueError) as error:
        raise SystemExit(f"error: {error}")
    lib.write_index()
    print(f"built {version['group']}/{version['id']} ({version['kind']}, engine {version['commit'][:12]})")


if __name__ == "__main__":
    main()
