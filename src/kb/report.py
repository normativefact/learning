"""Warnings and human-readable reports: per-concept gamma and map counts.

cf. provenance.py (gamma), cli.py (flags).
"""

from __future__ import annotations

from kb.model import KnowledgeMap
from kb.provenance import GROUNDED_ALIGNMENTS, gamma

GAMMA_THRESHOLD = 0.6


def warnings_for_map(m: KnowledgeMap, threshold: float = GAMMA_THRESHOLD) -> list[str]:
    warnings: list[str] = []
    if not m.schema_version_declared:
        warnings.append(f"{m.id}: missing schema_version (assuming 0 for legacy maps)")
    for c in m.concepts.values():
        if not c.notation:
            warnings.append(f"{c.id}: no notation")
        for tier in c.tiers:
            if not tier.probes:
                warnings.append(f"{c.id}.tier{tier.level}: no probes")
        g = gamma(c)
        if g < threshold:
            warnings.append(
                f"{c.id}: gamma {g:.2f} below threshold {threshold:.2f}"
            )
    return warnings


def report_text(m: KnowledgeMap, threshold: float = GAMMA_THRESHOLD) -> str:
    warnings = warnings_for_map(m, threshold)
    tiers = sum(len(c.tiers) for c in m.concepts.values())
    probes = sum(len(t.probes) for c in m.concepts.values() for t in c.tiers)
    lines = [
        f"report: {m.id} (schema_version {m.schema_version}, "
        f"{len(m.concepts)} concepts, {tiers} tiers, "
        f"{len(m.sources)} sources, {probes} probes)"
    ]
    for c in m.concepts.values():
        total = len(c.provenance)
        grounded = sum(1 for x in c.provenance if x.alignment in GROUNDED_ALIGNMENTS)
        inferred = sum(1 for x in c.provenance if x.alignment == "inferred")
        lines.append(
            f"  {c.id}: gamma={gamma(c):.3f} "
            f"({grounded}/{total} grounded, {inferred} inferred)"
        )
    if warnings:
        lines.append(f"warnings ({len(warnings)}):")
        lines.extend(f"  - {w}" for w in warnings)
    else:
        lines.append("warnings: none")
    return "\n".join(lines)
