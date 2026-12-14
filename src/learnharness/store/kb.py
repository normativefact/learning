"""Adapter between the knowledge database (kb) and the learning harness.

The only learnharness module that imports kb. Maps are read-only; the lookup
order is <vault>/knowledge/<id>.yaml, then <vault>/courses/<id>.yaml, then
packaged courses. Other layers receive plain dicts/tuples or `Course`.
cf. kb/view.py, store/courses.py, engine/submit.py.
"""

from __future__ import annotations

from importlib.resources import files
from pathlib import Path

import yaml

from kb import view as kb_view
from kb.load import load_map, parse_map
from kb.model import KnowledgeMap
from kb.project import to_course_yaml
from kb.view import ProbeView
from learnharness.model.topics import Course


def _map_from_course_text(text: str) -> KnowledgeMap | None:
    """A kb map stored under courses/ is accepted; a plain course YAML is not."""
    data = yaml.safe_load(text)
    if isinstance(data, dict) and "concepts" in data:
        return parse_map(data)
    return None


def find_kb_map(course_id: str, vault: Path | None = None) -> KnowledgeMap | None:
    """Locate a kb map for a course id in the vault lookup order."""
    if vault is not None:
        vault = Path(vault)
        knowledge = vault / "knowledge" / f"{course_id}.yaml"
        if knowledge.is_file():
            return load_map(knowledge)
        local = vault / "courses" / f"{course_id}.yaml"
        if local.is_file():
            return _map_from_course_text(local.read_text(encoding="utf-8"))
    packaged = files("learnharness").joinpath("resources", "courses", f"{course_id}.yaml")
    if packaged.is_file():
        return _map_from_course_text(packaged.read_text(encoding="utf-8"))
    return None


def course_from_map(m: KnowledgeMap) -> Course:
    """Project a map to the existing Course shape (validates prerequisites)."""
    from learnharness.store.courses import parse_course  # avoid import cycle

    return parse_course(to_course_yaml(m))


def writer_view_for(m: KnowledgeMap | None, concept_id: str, level: int) -> dict | None:
    if m is None:
        return None
    try:
        return kb_view.writer_view(m, concept_id, level)
    except KeyError:
        return None


def check_view_for(m: KnowledgeMap | None, concept_id: str, probe_id: str) -> ProbeView | None:
    if m is None:
        return None
    try:
        return kb_view.check_view(m, concept_id, probe_id)
    except KeyError:
        return None


def probe_properties_for(m: KnowledgeMap | None, concept_id: str, probe_id: str) -> tuple[str, ...]:
    pv = check_view_for(m, concept_id, probe_id)
    return pv.properties if pv is not None else ()


def tier_advance_info(m: KnowledgeMap | None, concept_id: str, level: int) -> tuple[str | None, int] | None:
    """Return (current tier's bridge property id, finest tier level), or None."""
    if m is None:
        return None
    try:
        cv = kb_view.concept_view(m, concept_id, level)
    except KeyError:
        return None
    concept = m.concepts[concept_id]
    max_tier = max((t.level for t in concept.tiers), default=0)
    bridge = cv.tier.bridge.property_id if cv.tier is not None and cv.tier.bridge is not None else None
    return bridge, max_tier
