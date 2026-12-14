"""kb command line: validate maps, project a map to a learnharness course.

Standalone from `learn`: this is the database side.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from kb.load import load_map
from kb.project import to_course_yaml
from kb.validate import validate_map


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kb", description="Validate and project compiled study maps.")
    sub = parser.add_subparsers(dest="command", required=True)

    v = sub.add_parser("validate", help="check one or more map files")
    v.add_argument("maps", nargs="+")

    p = sub.add_parser("project", help="emit the learnharness course YAML for a map")
    p.add_argument("map")
    p.add_argument("-o", "--output", help="write here instead of stdout")

    args = parser.parse_args(argv)
    if args.command == "validate":
        return _validate(args.maps)
    return _project(args.map, args.output)


def _validate(paths: list[str]) -> int:
    bad = 0
    for path in paths:
        try:
            m = load_map(path)
        except Exception as exc:  # noqa: BLE001 - report, do not traceback
            print(f"{path}: cannot load: {exc}", file=sys.stderr)
            bad += 1
            continue
        problems = validate_map(m)
        if problems:
            bad += 1
            print(f"{path}: {len(problems)} problem(s)", file=sys.stderr)
            for problem in problems:
                print(f"  - {problem}", file=sys.stderr)
        else:
            tiers = sum(len(c.tiers) for c in m.concepts.values())
            print(f"ok: {m.id} ({len(m.concepts)} concepts, {tiers} tiers)")
    return 1 if bad else 0


def _project(path: str, output: str | None) -> int:
    m = load_map(path)
    problems = validate_map(m)
    if problems:
        print(f"{path}: refusing to project an invalid map ({len(problems)} problems)", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        return 1
    text = to_course_yaml(m)
    if output:
        Path(output).write_text(text, encoding="utf-8")
        print(f"wrote {output}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
