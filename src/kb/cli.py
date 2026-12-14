"""kb command line: validate and report maps, project a map to a learnharness course.

Standalone from `learn`: this is the database side.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from kb.load import load_map
from kb.project import to_course_yaml
from kb.report import report_text, warnings_for_map
from kb.validate import validate_map


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kb", description="Validate and project compiled study maps.")
    sub = parser.add_subparsers(dest="command", required=True)

    v = sub.add_parser("validate", help="check one or more map files")
    v.add_argument("maps", nargs="+")
    v.add_argument("--strict", action="store_true", help="treat warnings as errors")
    v.add_argument("--report", action="store_true", help="print per-concept gamma and warnings")

    r = sub.add_parser("report", help="print per-concept gamma, map counts and warnings")
    r.add_argument("maps", nargs="+")

    p = sub.add_parser("project", help="emit the learnharness course YAML for a map")
    p.add_argument("map")
    p.add_argument("-o", "--output", help="write here instead of stdout")

    args = parser.parse_args(argv)
    if args.command == "validate":
        return _validate(args.maps, strict=args.strict, report=args.report)
    if args.command == "report":
        return _report(args.maps)
    return _project(args.map, args.output)


def _validate(paths: list[str], strict: bool = False, report: bool = False) -> int:
    bad = 0
    for path in paths:
        try:
            m = load_map(path)
        except Exception as exc:  # noqa: BLE001 - report, do not traceback
            print(f"{path}: cannot load: {exc}", file=sys.stderr)
            bad += 1
            continue
        problems = validate_map(m)
        warnings = warnings_for_map(m)
        if report:
            print(f"{path}:")
            print(report_text(m))
        if problems or (strict and warnings):
            bad += 1
            count = len(problems) + (len(warnings) if strict else 0)
            print(f"{path}: {count} problem(s)", file=sys.stderr)
            for problem in problems:
                print(f"  - {problem}", file=sys.stderr)
            if strict:
                for warning in warnings:
                    print(f"  - warning: {warning}", file=sys.stderr)
            else:
                for warning in warnings:
                    print(f"  warning: {warning}", file=sys.stderr)
        else:
            if not report:
                for warning in warnings:
                    print(f"warning: {warning}", file=sys.stderr)
            tiers = sum(len(c.tiers) for c in m.concepts.values())
            print(f"ok: {m.id} ({len(m.concepts)} concepts, {tiers} tiers)")
    return 1 if bad else 0


def _report(paths: list[str]) -> int:
    bad = 0
    for path in paths:
        try:
            m = load_map(path)
        except Exception as exc:  # noqa: BLE001 - report, do not traceback
            print(f"{path}: cannot load: {exc}", file=sys.stderr)
            bad += 1
            continue
        print(f"{path}:")
        print(report_text(m))
        problems = validate_map(m)
        if problems:
            bad += 1
            print(f"{path}: {len(problems)} problem(s)", file=sys.stderr)
            for problem in problems:
                print(f"  - {problem}", file=sys.stderr)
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
