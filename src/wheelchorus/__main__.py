"""Console interface."""

import argparse
import json
import sys
from pathlib import Path

from . import CheckError, compare


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__ + " Compare one release of local wheels.")
    parser.add_argument("inputs", nargs="+", type=Path, help="wheel or flat directory")
    parser.add_argument("--files", action="append", default=[], metavar="GLOB",
                        help="compare matching package paths (repeatable)")
    parser.add_argument("--json", action="store_true", help="emit schema 1 JSON")
    args = parser.parse_args(argv)
    try:
        paths = []
        for item in args.inputs:
            if item.is_dir():
                matches = [p for p in item.iterdir() if p.suffix == ".whl"]
                if not matches:
                    raise CheckError("no wheels in input directory")
                paths.extend(matches)
            else:
                paths.append(item)
        report = compare(paths, files=args.files)
    except (OSError, CheckError) as error:
        message = str(error) if isinstance(error, CheckError) else "cannot read directory"
        if args.json:
            print(json.dumps({"schema": 1, "error": message}))
        else:
            print("wheelchorus:", message, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        count = len(report["differences"])
        suffix = "" if count == 1 else "s"
        print(f"{len(paths)} wheels, {count} difference{suffix}")
        for diff in report["differences"]:
            print(json.dumps(diff["field"]))
            for variant in diff["variants"]:
                value = variant["value"]
                print(" ", "missing" if value is None else json.dumps(value),
                      "in", json.dumps(variant["wheels"]))
    return int(bool(report["differences"]))


if __name__ == "__main__":
    sys.exit(main())
