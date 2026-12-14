"""Schema-level validation: versions, ids, kinds, sources, notation, question types.

cf. model.py (data), load_v0.py (parsing), probes.py and provenance.py for the
rest of schema v0 validation.
"""

from __future__ import annotations

import re

from kb.model import Concept, KnowledgeMap, SUPPORTED_SCHEMA_VERSION

KEBAB_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
# Legacy samples use snake_case property ids (e.g. of_b); accept that shape for
# case/property ids only. Registry, concept and probe ids must be kebab-case.
LEGACY_ID_RE = re.compile(r"^[a-z0-9]+(?:[-_][a-z0-9]+)*$")
KINDS = ("fact", "concept", "procedure")
ANSWER_KINDS = ("numeric", "string", "bool", "expression")


def is_kebab(value: object) -> bool:
    return isinstance(value, str) and bool(KEBAB_RE.match(value))


def _id_problem(where: str, value: object, strict: bool = True) -> str | None:
    if not isinstance(value, str) or not value:
        return f"{where}: missing id"
    pattern = KEBAB_RE if strict else LEGACY_ID_RE
    if not pattern.match(value):
        return f"{where}: id {value!r} is not lowercase kebab-case"
    return None


def map_problems(m: KnowledgeMap) -> list[str]:
    problems: list[str] = []
    version = m.schema_version
    if not isinstance(version, int) or isinstance(version, bool):
        problems.append(f"{m.id}: schema_version must be an integer, got {version!r}")
    elif version < 0:
        problems.append(f"{m.id}: schema_version {version} must be non-negative")
    elif version > SUPPORTED_SCHEMA_VERSION:
        problems.append(
            f"{m.id}: schema_version {version} is newer than supported "
            f"{SUPPORTED_SCHEMA_VERSION}; upgrade kb"
        )
    problem = _id_problem(f"map {m.id!r}", m.id)
    if problem:
        problems.append(problem)
    problems += _source_problems(m)
    return problems


def _source_problems(m: KnowledgeMap) -> list[str]:
    problems: list[str] = []
    seen: set[str] = set()
    for s in m.sources:
        label = f"source {s.id!r}" if s.id else "source"
        for issue in s.issues:
            problems.append(f"{label}: {issue}")
        if not s.id:
            problems.append(f"{label}: missing id")
        else:
            if not is_kebab(s.id):
                problems.append(f"{label}: id {s.id!r} is not lowercase kebab-case")
            if s.id in seen:
                problems.append(f"source: duplicate source id {s.id!r}")
            seen.add(s.id)
        if not isinstance(s.citation, str) or not s.citation.strip():
            problems.append(f"{label}: missing citation")
        for field in ("url", "edition", "isbn", "checksum"):
            value = getattr(s, field)
            if value is not None and not isinstance(value, str):
                problems.append(f"{label}: {field} must be a string, got {value!r}")
        if s.unknown:
            problems.append(f"{label}: unknown field(s) {sorted(s.unknown)}")
    return problems


def notation_problems(m: KnowledgeMap) -> list[str]:
    problems: list[str] = []
    seen: dict[str, tuple[str, str, object]] = {}
    for c in m.concepts.values():
        local: set[str] = set()
        for n in c.notation:
            if n.symbol in local:
                problems.append(f"{c.id}: duplicate notation symbol {n.symbol!r}")
            local.add(n.symbol)
            if n.symbol in seen:
                other, other_meaning, other_type = seen[n.symbol]
                if other_meaning != n.meaning:
                    problems.append(
                        f"notation {n.symbol!r} means {n.meaning!r} in {c.id} "
                        f"but {other_meaning!r} in {other}"
                    )
                if other_type != n.type:
                    problems.append(
                        f"notation {n.symbol!r} type {n.type!r} in {c.id} "
                        f"but {other_type!r} in {other}"
                    )
            else:
                seen[n.symbol] = (c.id, n.meaning, n.type)
    return problems


def concept_schema_problems(c: Concept) -> list[str]:
    problems: list[str] = []
    problem = _id_problem(f"{c.id or 'concept'}", c.id)
    if problem:
        problems.append(problem)
    if c.kind not in KINDS:
        problems.append(f"{c.id}: unknown kind {c.kind!r} (allowed: {', '.join(KINDS)})")
    for source in c.sources:
        if not isinstance(source, str) or not source.strip():
            problems.append(f"{c.id}: empty source reference")
    for n in c.notation:
        if not n.symbol.strip() or not n.meaning.strip():
            problems.append(f"{c.id}: notation requires symbol and meaning")
        if n.type is not None and (not isinstance(n.type, str) or not n.type.strip()):
            problems.append(f"{c.id}: notation {n.symbol!r} type must be a non-empty string")
    seen_qt: set[str] = set()
    for q in c.question_types:
        qlabel = f"{c.id}.question_type {q.id!r}" if q.id else f"{c.id}.question_type"
        problem = _id_problem(qlabel, q.id)
        if problem:
            problems.append(problem)
        elif q.id in seen_qt:
            problems.append(f"{c.id}: duplicate question_type id {q.id!r}")
        seen_qt.add(q.id)
        if not isinstance(q.description, str):
            problems.append(f"{qlabel}: description must be a string")
    for case_id in c.cases:
        problem = _id_problem(f"{c.id}.case {case_id!r}", case_id, strict=False)
        if problem:
            problems.append(problem)
    for p in c.properties:
        plabel = f"{c.id}.property {p.id!r}" if p.id else f"{c.id}.property"
        problem = _id_problem(plabel, p.id, strict=False)
        if problem:
            problems.append(problem)
        if p.unit is not None and (not isinstance(p.unit, str) or not p.unit.strip()):
            problems.append(f"{plabel}: unit must be a non-empty string")
        if p.answer_kind is not None and p.answer_kind not in ANSWER_KINDS:
            problems.append(
                f"{plabel}: unknown answer_kind {p.answer_kind!r} "
                f"(allowed: {', '.join(ANSWER_KINDS)})"
            )
    return problems
