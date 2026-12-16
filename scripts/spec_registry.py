#!/usr/bin/env python3
"""Loader, validator, and resolver for Layer 2 domain_specs/ and methods/.

Reads plain YAML files from top-level ``domain_specs/`` and ``methods/``
directories (decoupled from ``.opencode/``). Zero database dependencies.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DOMAINS_DIR = REPO_ROOT / "domain_specs"
DEFAULT_METHODS_DIR = REPO_ROOT / "methods"

VALID_ATOMICITY = {"atomic", "non_atomic"}
VALID_VERIFIERS = {"rubric", "exact", "numeric", "sympy", "choice", "code_test"}


class SpecValidationError(ValueError):
    """Raised when a domain spec or method YAML violates the contract."""


def _load_yaml_dir(directory: Path) -> dict[str, tuple[Path, dict[str, Any]]]:
    if not directory.exists():
        return {}
    entries: dict[str, tuple[Path, dict[str, Any]]] = {}
    for path in sorted(directory.glob("*.yaml")):
        if path.name.startswith("_"):
            continue
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise SpecValidationError(f"{path}: expected a YAML mapping")
        spec_id = raw.get("id")
        if not isinstance(spec_id, str) or not spec_id.strip():
            raise SpecValidationError(f"{path}: missing non-empty string 'id'")
        if spec_id != path.stem:
            raise SpecValidationError(
                f"{path}: id {spec_id!r} must match filename stem {path.stem!r}"
            )
        entries[spec_id] = (path, raw)
    return entries


def validate_method(path: Path, data: dict[str, Any]) -> dict[str, Any]:
    version = data.get("version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise SpecValidationError(f"{path}: 'version' must be an integer >= 1")
    summary = data.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        raise SpecValidationError(f"{path}: 'summary' must be a non-empty string")
    atomicity = data.get("target_atomicity")
    if (
        not isinstance(atomicity, list)
        or not atomicity
        or not all(isinstance(a, str) and a in VALID_ATOMICITY for a in atomicity)
    ):
        raise SpecValidationError(
            f"{path}: 'target_atomicity' must be a non-empty subset of {sorted(VALID_ATOMICITY)}"
        )
    steps = data.get("steps")
    if not isinstance(steps, list) or not steps:
        raise SpecValidationError(f"{path}: 'steps' must be a non-empty list")
    for idx, step in enumerate(steps):
        if not isinstance(step, dict) or not isinstance(step.get("name"), str) or not step["name"].strip():
            raise SpecValidationError(f"{path}: steps[{idx}] must have a non-empty 'name'")
    return data


def validate_domain_spec(
    path: Path, data: dict[str, Any], known_methods: set[str]
) -> dict[str, Any]:
    for field in ("domain", "title", "default_method"):
        val = data.get(field)
        if not isinstance(val, str) or not val.strip():
            raise SpecValidationError(f"{path}: {field!r} must be a non-empty string")
    if data["default_method"] not in known_methods:
        raise SpecValidationError(
            f"{path}: default_method {data['default_method']!r} not found in methods/"
        )
    if not isinstance(data.get("anki_opt_in"), bool):
        raise SpecValidationError(f"{path}: 'anki_opt_in' must be a boolean")
    rungs = data.get("target_rungs")
    if (
        not isinstance(rungs, list)
        or not rungs
        or not all(isinstance(r, int) and not isinstance(r, bool) and 0 <= r <= 4 for r in rungs)
    ):
        raise SpecValidationError(f"{path}: 'target_rungs' must be a non-empty list of ints 0..4")
    verifiers = data.get("verifier_preference")
    if (
        not isinstance(verifiers, list)
        or not verifiers
        or not all(isinstance(v, str) and v in VALID_VERIFIERS for v in verifiers)
    ):
        raise SpecValidationError(
            f"{path}: 'verifier_preference' must be a non-empty subset of {sorted(VALID_VERIFIERS)}"
        )
    return data


def load_registry(
    *,
    domains_dir: Path = DEFAULT_DOMAINS_DIR,
    methods_dir: Path = DEFAULT_METHODS_DIR,
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Load and validate all method specs and domain specs."""
    raw_methods = _load_yaml_dir(methods_dir)
    methods = {mid: validate_method(path, data) for mid, (path, data) in raw_methods.items()}

    raw_domains = _load_yaml_dir(domains_dir)
    domains = {
        did: validate_domain_spec(path, data, set(methods.keys()))
        for did, (path, data) in raw_domains.items()
    }
    return domains, methods


def resolve_domain(
    domain_id: str,
    *,
    method_override: str | None = None,
    domains_dir: Path = DEFAULT_DOMAINS_DIR,
    methods_dir: Path = DEFAULT_METHODS_DIR,
) -> dict[str, Any]:
    """Resolve a domain spec together with its active method spec."""
    domains, methods = load_registry(domains_dir=domains_dir, methods_dir=methods_dir)
    domain_spec = domains.get(domain_id)
    if domain_spec is None:
        raise LookupError(f"domain spec not found: {domain_id}")
    method_id = method_override or domain_spec["default_method"]
    method_spec = methods.get(method_id)
    if method_spec is None:
        raise LookupError(f"method spec not found: {method_id}")
    effective_defaults = dict(method_spec.get("defaults") or {})
    effective_defaults.update(domain_spec.get("method_overrides") or {})
    return {
        "domain_spec_id": domain_spec["id"],
        "method_id": method_spec["id"],
        "domain_spec": domain_spec,
        "method_spec": method_spec,
        "effective_defaults": effective_defaults,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Layer 2 domain_specs/ and methods/ registry CLI")
    parser.add_argument("--domains-dir", type=Path, default=DEFAULT_DOMAINS_DIR)
    parser.add_argument("--methods-dir", type=Path, default=DEFAULT_METHODS_DIR)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("validate", help="Validate all domain_specs/*.yaml and methods/*.yaml")
    sub.add_parser("list-domains", help="List validated domain specs")
    sub.add_parser("list-methods", help="List validated method specs")

    p_res = sub.add_parser("resolve", help="Resolve a domain spec with its active method")
    p_res.add_argument("domain_id")
    p_res.add_argument("--method", help="Optional method_id override")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "validate":
            domains, methods = load_registry(
                domains_dir=args.domains_dir, methods_dir=args.methods_dir
            )
            result: Any = {
                "valid": True,
                "domains": sorted(domains.keys()),
                "methods": sorted(methods.keys()),
            }
        elif args.command == "list-domains":
            domains, _ = load_registry(domains_dir=args.domains_dir, methods_dir=args.methods_dir)
            result = list(domains.values())
        elif args.command == "list-methods":
            _, methods = load_registry(domains_dir=args.domains_dir, methods_dir=args.methods_dir)
            result = list(methods.values())
        elif args.command == "resolve":
            result = resolve_domain(
                args.domain_id,
                method_override=args.method,
                domains_dir=args.domains_dir,
                methods_dir=args.methods_dir,
            )
        else:
            raise ValueError(f"unknown command: {args.command}")
        print(json.dumps(result, indent=2))
        return 0
    except (SpecValidationError, LookupError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
