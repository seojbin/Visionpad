"""Change a version's status (the only change a built version allows), then rewrite the index.

    .venv\\Scripts\\python.exe usertest\\usertest3\\tools\\status.py map/connected-roads chosen

A chosen capture or transform built from a branch ut3/<group>/<id> can then be merged through a pull
request; archived versions stay in the library but are not offered in a session by default.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "common"))

from build import library, schema   # noqa: E402


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("version", help="<group>/<id>")
    p.add_argument("status", choices=schema.STATUSES)
    p.add_argument("--versions", default=str(HERE.parent / "versions"), help=argparse.SUPPRESS)
    args = p.parse_args(argv)
    group, _, vid = args.version.partition("/")
    lib = library.Library(args.versions)
    try:
        lib.set_status(group, vid, args.status)
    except schema.VersionError as error:
        raise SystemExit(f"error: {error}")
    lib.write_index()
    print(f"{group}/{vid}: {args.status}")


if __name__ == "__main__":
    main()
