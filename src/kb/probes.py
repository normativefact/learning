"""Validation of structured probes and verifiers (schema v0).

Checks verifier shape per kind, sympy expressions, probe references, and
case-pinned exact/numeric answers against the property table.
cf. model.py, schema.py, load_v0.py.
"""

from __future__ import annotations

import sympy

from kb.model import Concept, Probe, Verifier
from kb.schema import is_kebab

VERIFIER_KINDS = ("exact", "sympy", "numeric", "choice", "rubric")


def probe_problems(c: Concept) -> list[str]:
    problems: list[str] = []
    by_id = {p.id: p for p in c.properties}
    for tier in c.tiers:
        seen_ids: set[str] = set()
        for index, probe in enumerate(tier.probes):
            problems += _probe_problems(c, tier.level, index, probe, seen_ids, by_id)
    return problems


def _probe_problems(c, level, index, probe, seen_ids, by_id) -> list[str]:
    problems: list[str] = []
    label = probe.id if probe.id else f"probe[{index}]"
    prefix = f"{c.id}.tier{level}.{label}"
    for issue in probe.issues:
        problems.append(f"{prefix}: {issue}")
    if probe.unknown:
        problems.append(f"{prefix}: unknown field(s) {sorted(probe.unknown)}")
    bare = probe.id is None and probe.verifier is None
    if probe.id is not None:
        if not probe.id:
            problems.append(f"{prefix}: missing id")
        elif not is_kebab(probe.id):
            problems.append(f"{prefix}: id {probe.id!r} is not lowercase kebab-case")
        elif probe.id in seen_ids:
            problems.append(f"{prefix}: duplicate probe id {probe.id!r}")
        seen_ids.add(probe.id)
    elif probe.verifier is not None:
        problems.append(f"{prefix}: missing id")
    if not isinstance(probe.prompt, str) or not probe.prompt.strip():
        problems.append(f"{prefix}: prompt must be a non-empty string")
    if probe.case is not None and probe.case not in c.cases:
        problems.append(f"{prefix}: unknown case {probe.case!r}")
    for pid in probe.properties:
        if pid not in by_id:
            problems.append(f"{prefix}: unknown property {pid!r}")
    if probe.verifier is None:
        if not bare:
            problems.append(f"{prefix}: missing verifier")
    else:
        problems += _verifier_problems(prefix, probe, probe.verifier, c, by_id)
    return problems


def _verifier_problems(prefix, probe, v: Verifier, c, by_id) -> list[str]:
    problems: list[str] = []
    for issue in v.issues:
        problems.append(f"{prefix}: {issue}")
    if v.kind not in VERIFIER_KINDS:
        problems.append(
            f"{prefix}: unsupported verifier kind {v.kind!r} "
            f"(allowed: {', '.join(VERIFIER_KINDS)})"
        )
        return problems
    if v.unknown:
        problems.append(f"{prefix}: unknown verifier field(s) {sorted(v.unknown)}")
    if v.kind == "exact":
        if v.value is None:
            problems.append(f"{prefix}: exact verifier requires a value")
    elif v.kind == "sympy":
        problems += _sympy_problems(prefix, v)
    elif v.kind == "numeric":
        if v.value is None:
            problems.append(f"{prefix}: numeric verifier requires a value")
        tol = v.tolerance
        if tol is None:
            problems.append(f"{prefix}: numeric verifier requires a tolerance")
        elif isinstance(tol, bool) or not isinstance(tol, (int, float)):
            problems.append(f"{prefix}: numeric tolerance must be a number, got {tol!r}")
        elif tol <= 0:
            problems.append(f"{prefix}: numeric tolerance must be positive, got {tol!r}")
    elif v.kind == "choice":
        opts = v.options
        if not isinstance(opts, (tuple, list)) or not opts:
            problems.append(f"{prefix}: choice verifier requires non-empty options")
        elif v.answer is None:
            problems.append(f"{prefix}: choice verifier requires an answer")
        elif v.answer not in opts:
            problems.append(f"{prefix}: choice answer {v.answer!r} is not in options")
    elif v.kind == "rubric":
        crit = v.criteria
        if not isinstance(crit, (tuple, list)) or not crit:
            problems.append(f"{prefix}: rubric verifier requires non-empty criteria")
        elif any(not isinstance(x, str) or not x.strip() for x in crit):
            problems.append(f"{prefix}: rubric criteria must be non-empty strings")
    if v.kind in ("exact", "numeric") and probe.case in c.cases and v.value is not None:
        problems += _pinned_problems(prefix, probe, v, c, by_id)
    return problems


def _sympy_problems(prefix: str, v: Verifier) -> list[str]:
    problems: list[str] = []
    if not isinstance(v.expr, str) or not v.expr.strip():
        problems.append(f"{prefix}: sympy verifier requires a non-empty expr")
    else:
        try:
            sympy.sympify(v.expr)
        except Exception as exc:  # noqa: BLE001 - surface parse failure as validation error
            problems.append(f"{prefix}: sympy expr {v.expr!r} does not parse: {exc}")
    if not isinstance(v.answer_symbol, str) or not v.answer_symbol.strip():
        problems.append(f"{prefix}: sympy verifier requires a non-empty answer_symbol")
    return problems


def _pinned_problems(prefix, probe: Probe, v: Verifier, c, by_id) -> list[str]:
    pids = list(probe.properties) or [p.id for p in c.properties]
    candidates = [by_id[pid] for pid in pids if pid in by_id]
    if not candidates:
        return []
    for p in candidates:
        if probe.case in p.values and _agrees(v.kind, v.value, p.values[probe.case]):
            return []
    expected = ", ".join(f"{p.id}={p.values.get(probe.case)!r}" for p in candidates)
    return [
        f"{prefix}: case-pinned {v.kind} verifier value {v.value!r} "
        f"does not agree with case {probe.case!r} property value(s) ({expected})"
    ]


def _agrees(kind: str, actual: object, expected: object) -> bool:
    if kind == "exact":
        return str(actual).strip() == str(expected).strip()
    return _numeric_agrees(actual, expected)


def _numeric_agrees(actual: object, expected: object) -> bool:
    if str(actual).strip() == str(expected).strip():
        return True
    try:
        a = sympy.sympify(actual)
        b = sympy.sympify(expected)
        return bool(sympy.simplify(a - b) == 0)
    except Exception:  # noqa: BLE001 - fall back to string comparison
        return False
