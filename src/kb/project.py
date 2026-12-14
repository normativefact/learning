"""Project a knowledge map into the course shape learnharness already reads.

The projection is the seam. The harness needs id/title/kind/prereqs/summary/sources
and question_types to sequence topics and brief the writer; it does not need tiers,
witnesses or cases. Tier-aware briefs come later through a wider adapter
(cf. docs/KNOWLEDGE_DB.md).

This module knows the Course YAML shape but never imports learnharness.
"""

from __future__ import annotations

import yaml

from kb.model import Concept, KnowledgeMap


def to_course_dict(m: KnowledgeMap) -> dict:
    return {
        "id": m.id,
        "title": m.title,
        "topics": [_topic(m, c) for c in m.concepts.values()],
    }


def to_course_yaml(m: KnowledgeMap) -> str:
    return yaml.safe_dump(to_course_dict(m), sort_keys=False, allow_unicode=True)


def _topic(m: KnowledgeMap, c: Concept) -> dict:
    citations = {s.id: s.citation for s in m.sources}
    topic: dict = {
        "id": c.id,
        "title": c.title,
        "kind": c.kind,
        "prereqs": list(c.prereqs),
        "summary": " ".join(c.summary.split()),
    }
    if c.sources:
        topic["sources"] = [citations.get(s, s) for s in c.sources]
    if c.question_types:
        topic["question_types"] = [
            {"id": q.id, "description": q.description} for q in c.question_types
        ]
    return topic
