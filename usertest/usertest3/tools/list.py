"""Print the version library by group and status.

    .venv\\Scripts\\python.exe usertest\\usertest3\\tools\\list.py [--group G] [--status S]
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "common"))

from build import library, schema   # noqa: E402


def lines(lib, group=None, status=None):
    out, current = [], None
    versions = [v for v in lib.all() if (not group or v["group"] == group) and (not status or v["status"] == status)]
    for v in sorted(versions, key=lambda v: (v["group"], schema.STATUSES.index(v["status"]), v["created"], v["id"])):
        if v["group"] != current:
            current = v["group"]
            out.append(f"{current}")
        source = v["source"]
        where = {"capture": lambda: f"{source['commit'][:12]} {source['page']}" + (f" on {source['branch']}" if source.get("branch") else "")
                 + "".join(f" {k}={value}" for k, value in source.get("settings", {}).items()),
                 "transform": lambda: f"{source['from']} + {'+'.join(source['transforms'])}",
                 "iconset": lambda: f"{source['commit'][:12]} {len(source['symbols'])} symbols, frame {source['frame']}"}
        detail = where.get(v["kind"], lambda: "")()
        out.append(f"  {v['status']:<9} {v['id']:<14} {v['kind']:<9} {detail}  {v['name']}")
    return out or ["(no versions)"]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--group")
    p.add_argument("--status", choices=schema.STATUSES)
    p.add_argument("--versions", default=str(HERE.parent / "versions"), help=argparse.SUPPRESS)
    args = p.parse_args(argv)
    print("\n".join(lines(library.Library(args.versions), args.group, args.status)))


if __name__ == "__main__":
    main()
