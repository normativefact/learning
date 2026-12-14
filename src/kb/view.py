"""Tier-aware read views over a validated KnowledgeMap (the harness seam).

Pure functions: no learnharness imports, no map mutation. Writer/concept views
strip verifier internals and other tiers' answers; `check_view` alone carries
full probe verifiers to the check path. cf. docs/DATABASE_DESIGN.md section 6.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from kb.model import Concept, KnowledgeMap, Notation, Property, Tier, Verifier


@dataclass(frozen=True)
class CaseView:
    id: str
    description: str


@dataclass(frozen=True)
class PropertyView:
    id: str
    question: str
    values: dict[str, object] = field(default_factory=dict)
    unit: str | None = None
    answer_kind: str | None = None


@dataclass(frozen=True)
class BridgeView:
    property_id: str
    question: str
    witness: tuple[CaseView, CaseView]
    witness_values: tuple[str, str]


@dataclass(frozen=True)
class ProbeView:
    id: str | None
    prompt: str
    case: str | None = None
    properties: tuple[str, ...] = ()
    verifier: Verifier | None = None  # only populated by check_view


@dataclass(frozen=True)
class TierView:
    level: int
    name: str
    preserves: tuple[PropertyView, ...]
    omits: tuple[PropertyView, ...]
    bridge: BridgeView | None = None
    probes: tuple[ProbeView, ...] = ()


@dataclass(frozen=True)
class QuestionTypeView:
    id: str
    description: str = ""


@dataclass(frozen=True)
class ConceptView:
    id: str
    title: str
    kind: str
    prereqs: tuple[str, ...]
    summary: str
    notation: tuple[Notation, ...]
    tier: TierView | None
    question_types: tuple[QuestionTypeView, ...]


def _concept(m: KnowledgeMap, concept_id: str) -> Concept:
    try:
        return m.concepts[concept_id]
    except KeyError:
        raise KeyError(f"unknown concept {concept_id!r} in map {m.id!r}") from None


def _tier(c: Concept, level: int) -> Tier:
    for t in c.tiers:
        if t.level == level:
            return t
    raise KeyError(f"concept {c.id!r} has no tier {level}")


def _value_text(value: object | None) -> str:
    return "" if value is None else str(value)


def _tier_view(c: Concept, tier: Tier) -> TierView:
    by_id = {p.id: p for p in c.properties}
    preserves = tuple(
        PropertyView(p.id, p.question, dict(p.values), p.unit, p.answer_kind)
        for p in (by_id.get(pid) for pid in tier.preserves) if p is not None
    )
    omits = tuple(
        PropertyView(p.id, p.question)
        for p in (by_id.get(pid) for pid in tier.omits) if p is not None
    )
    bridge = None
    if tier.bridge is not None:
        prop = by_id.get(tier.bridge.property)
        w0, w1 = tier.bridge.witness
        values = prop.values if prop is not None else {}
        bridge = BridgeView(
            tier.bridge.property, prop.question if prop is not None else "",
            (CaseView(w0, c.cases.get(w0, "")), CaseView(w1, c.cases.get(w1, ""))),
            (_value_text(values.get(w0)), _value_text(values.get(w1))),
        )
    probes = tuple(
        ProbeView(p.id, p.prompt, p.case, tuple(p.properties)) for p in tier.probes
    )
    return TierView(tier.level, tier.name, preserves, omits, bridge, probes)


def concept_view(m: KnowledgeMap, concept_id: str, level: int | None = None) -> ConceptView:
    c = _concept(m, concept_id)
    tier = _tier_view(c, _tier(c, level)) if level is not None else None
    qts = tuple(QuestionTypeView(q.id, q.description) for q in c.question_types)
    return ConceptView(c.id, c.title, c.kind, tuple(c.prereqs), c.summary,
                       tuple(c.notation), tier, qts)


def course_view(m: KnowledgeMap) -> tuple[ConceptView, ...]:
    return tuple(concept_view(m, concept_id) for concept_id in m.concepts)


def _property_dict(p: PropertyView, include_values: bool) -> dict:
    d: dict = {"id": p.id, "question": p.question}
    if include_values:
        if p.unit is not None:
            d["unit"] = p.unit
        if p.answer_kind is not None:
            d["answer_kind"] = p.answer_kind
        d["values"] = dict(p.values)
    return d


def _probe_dict(p: ProbeView) -> dict:
    d: dict = {"id": p.id, "prompt": p.prompt, "properties": list(p.properties)}
    if p.case is not None:
        d["case"] = p.case
    return d


def _notation_dict(n: Notation) -> dict:
    d: dict = {"symbol": n.symbol, "meaning": n.meaning}
    if n.type is not None:
        d["type"] = n.type
    return d


def _tier_dict(t: TierView) -> dict:
    bridge = None
    if t.bridge is not None:
        bridge = {
            "property_id": t.bridge.property_id,
            "question": t.bridge.question,
            "witness": [{"id": w.id, "description": w.description} for w in t.bridge.witness],
            "witness_values": list(t.bridge.witness_values),
        }
    return {
        "level": t.level,
        "name": t.name,
        "preserves": [_property_dict(p, True) for p in t.preserves],
        "omits": [_property_dict(p, False) for p in t.omits],
        "bridge": bridge,
        "probes": [_probe_dict(p) for p in t.probes],
    }


def writer_view(m: KnowledgeMap, concept_id: str, level: int) -> dict:
    """JSON-able brief input for the writer at one tier; no verifiers or learner data."""
    cv = concept_view(m, concept_id, level)
    return {
        "id": cv.id,
        "title": cv.title,
        "kind": cv.kind,
        "prereqs": list(cv.prereqs),
        "summary": cv.summary,
        "notation": [_notation_dict(n) for n in cv.notation],
        "question_types": [{"id": q.id, "description": q.description} for q in cv.question_types],
        "tier": _tier_dict(cv.tier) if cv.tier is not None else None,
    }


def check_view(m: KnowledgeMap, concept_id: str, probe_id: str) -> ProbeView:
    """Full probe view including the verifier, for the engine check path only."""
    c = _concept(m, concept_id)
    if probe_id is None:
        raise KeyError(f"no probe id given for concept {concept_id!r}")
    for tier in c.tiers:
        for probe in tier.probes:
            if probe.id == probe_id:
                return ProbeView(probe.id, probe.prompt, probe.case,
                                 tuple(probe.properties), probe.verifier)
    raise KeyError(f"no probe {probe_id!r} in concept {concept_id!r}")
