"""Read a map from YAML into the pure dataclasses in model.py.

cf. samples/conditional-probability.yaml for the file shape,
load_v0.py for tolerant parsing of schema v0 substructures.
"""

from __future__ import annotations

from pathlib import Path

import yaml

from kb.load_v0 import parse_claim, parse_probe, parse_question_type, parse_source
from kb.model import Bridge, Concept, KnowledgeMap, Notation, Property, Tier


def load_map(path: str | Path) -> KnowledgeMap:
    return parse_map(yaml.safe_load(Path(path).read_text(encoding="utf-8")))


def parse_map(data: dict) -> KnowledgeMap:
    if not isinstance(data, dict):
        raise ValueError("map must be a mapping")
    concepts: dict[str, Concept] = {}
    for raw in data.get("concepts", []) or []:
        concept = _concept(raw)
        if concept.id in concepts:
            raise ValueError(f"duplicate concept id {concept.id!r}")
        concepts[concept.id] = concept
    raw_sources = data.get("sources") or []
    if not isinstance(raw_sources, (list, tuple)):
        raw_sources = [raw_sources]
    declared = "schema_version" in data
    version = data.get("schema_version", 0)
    return KnowledgeMap(
        id=str(data["id"]),
        title=str(data["title"]),
        concepts=concepts,
        schema_version=version,
        sources=tuple(parse_source(s) for s in raw_sources),
        schema_version_declared=declared,
    )


def _concept(raw: dict) -> Concept:
    return Concept(
        id=str(raw["id"]),
        title=str(raw["title"]),
        kind=str(raw["kind"]),
        prereqs=tuple(raw.get("prereqs", []) or []),
        summary=(raw.get("summary") or "").strip(),
        sources=tuple(str(s) for s in raw.get("sources", []) or []),
        notation=tuple(
            Notation(
                symbol=str(n.get("symbol", "")),
                meaning=str(n.get("meaning", "")),
                type=n.get("type"),
            )
            for n in raw.get("notation", []) or []
        ),
        cases={str(k): str(v) for k, v in (raw.get("cases") or {}).items()},
        properties=tuple(
            Property(
                id=str(p.get("id", "")),
                question=str(p.get("question", "")),
                values={str(k): v for k, v in (p.get("values") or {}).items()},
                unit=p.get("unit"),
                answer_kind=p.get("answer_kind"),
            )
            for p in raw.get("properties", []) or []
        ),
        tiers=tuple(_tier(t) for t in raw.get("tiers", []) or []),
        unfolds_into=tuple(raw.get("unfolds_into", []) or []),
        question_types=tuple(
            parse_question_type(q) for q in raw.get("question_types", []) or []
        ),
        provenance=tuple(
            parse_claim(claim) for claim in raw.get("provenance", []) or []
        ),
    )


def _tier(raw: dict) -> Tier:
    bridge = None
    if raw.get("bridge"):
        b = raw["bridge"]
        witness = b["witness"]
        bridge = Bridge(property=str(b["property"]), witness=(str(witness[0]), str(witness[1])))
    return Tier(
        level=int(raw["level"]),
        name=str(raw.get("name", "")),
        blocks=tuple(frozenset(str(c) for c in block) for block in raw.get("blocks", []) or []),
        preserves=tuple(str(p) for p in raw.get("preserves", []) or []),
        omits=tuple(str(p) for p in raw.get("omits", []) or []),
        bridge=bridge,
        probes=tuple(parse_probe(p) for p in raw.get("probes", []) or []),
    )
