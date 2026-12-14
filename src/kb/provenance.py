"""Claim-level provenance validation and the grounded fraction gamma(concept).

gamma = grounded / total claims, where exact and fuzzy count as grounded;
inferred and ungrounded count against gamma (docs/DATABASE_DESIGN.md §7).
cf. model.py, schema.py, report.py.
"""

from __future__ import annotations

from dataclasses import fields, is_dataclass

from kb.model import Concept, KnowledgeMap

ALIGNMENTS = ("exact", "fuzzy", "inferred", "ungrounded")
GROUNDED_ALIGNMENTS = frozenset({"exact", "fuzzy"})


def gamma(concept: Concept) -> float:
    """Grounded fraction of a concept's claims; no claims means ungrounded (0.0)."""
    total = len(concept.provenance)
    if total == 0:
        return 0.0
    grounded = sum(1 for claim in concept.provenance if claim.alignment in GROUNDED_ALIGNMENTS)
    return grounded / total


def provenance_problems(m: KnowledgeMap, c: Concept) -> list[str]:
    problems: list[str] = []
    known_sources = {s.id for s in m.sources if s.id}
    for index, claim in enumerate(c.provenance):
        where = f"{c.id}: provenance[{index}]"
        for issue in claim.issues:
            problems.append(f"{where}: {issue}")
        if not isinstance(claim.claim, str) or not claim.claim.strip():
            problems.append(f"{where}: missing claim path")
        elif not path_resolves(c, claim.claim):
            problems.append(f"{where}: claim path {claim.claim!r} does not resolve")
        if not isinstance(claim.source, str) or not claim.source.strip():
            problems.append(f"{where}: missing source")
        elif claim.source not in known_sources and claim.source not in c.sources:
            problems.append(
                f"{where}: source {claim.source!r} is not in map sources or concept sources"
            )
        if claim.alignment not in ALIGNMENTS:
            problems.append(
                f"{where}: invalid alignment {claim.alignment!r} "
                f"(allowed: {', '.join(ALIGNMENTS)})"
            )
        if claim.quote is not None and not isinstance(claim.quote, str):
            problems.append(f"{where}: quote must be a string")
        if claim.alignment in GROUNDED_ALIGNMENTS:
            if not isinstance(claim.quote, str) or not claim.quote.strip():
                problems.append(f"{where}: {claim.alignment} alignment requires a non-empty quote")
        if claim.char_interval is not None:
            problems += _interval_problems(where, claim.char_interval)
    return problems


def _interval_problems(where: str, ci: object) -> list[str]:
    if not isinstance(ci, (tuple, list)) or len(ci) != 2:
        return [f"{where}: char_interval must be [start, end]"]
    start, end = ci
    if any(isinstance(x, bool) or not isinstance(x, int) for x in (start, end)):
        return [f"{where}: char_interval bounds must be integers"]
    if start < 0 or end < 0:
        return [f"{where}: char_interval must be non-negative, got [{start}, {end}]"]
    if not start < end:
        return [f"{where}: char_interval start must be < end, got [{start}, {end}]"]
    return []


def path_resolves(root: object, path: str) -> bool:
    """Does a dotted path resolve to a non-None value inside the concept?"""
    current = root
    for part in path.split("."):
        if not part:
            return False
        if isinstance(current, dict):
            if part not in current:
                return False
            current = current[part]
        elif isinstance(current, (list, tuple)):
            try:
                index = int(part)
            except ValueError:
                return False
            if index < 0 or index >= len(current):
                return False
            current = current[index]
        elif is_dataclass(current) and not isinstance(current, type):
            if part not in {f.name for f in fields(current)}:
                return False
            current = getattr(current, part)
        else:
            return False
    return current is not None
