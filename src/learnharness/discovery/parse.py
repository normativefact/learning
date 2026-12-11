"""Read the discovery reply into a YAML-shaped course dict, topic sources and bank entries.

Problems that cannot be repaired by code (a bank entry for an unknown topic, a
missing question) drop that entry and are logged. cf. verify.py for source checks.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from learnharness.grading.schema import extract_json
from learnharness.model.sources import SOURCE_KINDS, TIER_PUBLISHED, TIER_SOLUTION, BankEntry, Source


@dataclass
class Discovery:
    course: dict                                   # shaped like a course YAML, without topic sources
    topic_sources: dict[str, list[Source]] = field(default_factory=dict)
    bank: list[BankEntry] = field(default_factory=list)
    log: list[str] = field(default_factory=list)


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-") or "course"


def _source(d: dict) -> Source:
    s = Source.from_dict(d)
    return s if s.kind in SOURCE_KINDS else Source(s.url, s.title, "reference", s.excerpt)


def parse_discovery(text: str) -> Discovery:
    data = extract_json(text)
    raw = data.get("course")
    if not isinstance(raw, dict) or not raw.get("topics"):
        raise ValueError("reply has no course with topics")
    course = {"id": slugify(raw.get("id") or raw.get("title") or "course"), "title": str(raw.get("title") or raw.get("id")), "topics": []}
    out = Discovery(course)
    for t in raw["topics"]:
        tid = slugify(t["id"])
        out.topic_sources[tid] = [_source(s) for s in t.get("sources") or [] if isinstance(s, dict) and s.get("url")]
        course["topics"].append({
            "id": tid, "title": str(t["title"]), "kind": str(t["kind"]).lower(),
            "prereqs": [slugify(p) for p in t.get("prereqs") or []],
            "summary": str(t.get("summary") or "").strip(),
            "question_types": [{"id": slugify(q["id"]), "description": str(q.get("description") or "")}
                               for q in t.get("question_types") or [] if isinstance(q, dict) and q.get("id")],
        })
    known, counts = set(out.topic_sources), {}
    for b in data.get("bank") or []:
        tid = slugify(b.get("topic_id", ""))
        raw_sources = b.get("sources") or ([b["source"]] if b.get("source") else [])
        sources = [_source(s) for s in raw_sources if isinstance(s, dict) and s.get("url")]
        if tid not in known:
            out.log.append(f"dropped bank entry: unknown topic {tid!r}")
        elif not (str(b.get("question") or "").strip() and str(b.get("answer_material") or "").strip()):
            out.log.append(f"dropped bank entry for {tid}: no question or no answer material")
        elif not sources:
            out.log.append(f"dropped bank entry for {tid}: no source")
        else:
            counts[tid] = counts.get(tid, 0) + 1
            tier = TIER_PUBLISHED if b.get("tier") in (1, "1") else TIER_SOLUTION
            out.bank.append(BankEntry(f"{tid}-{counts[tid]}", tid, str(b["question"]).strip(),
                                      str(b["answer_material"]).strip(), tier, sources))
    return out
