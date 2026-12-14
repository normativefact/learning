"""Load courses from YAML or from a knowledge map.

Lookup order: <vault>/knowledge/<id>.yaml, then <vault>/courses/<id>.yaml,
then the packaged resources/courses/<id>.yaml. The course YAML shape is shown
in resources/courses/intro-probability.yaml.
cf. model/topics.py for the Course type, store/kb.py for the kb adapter.
"""

from __future__ import annotations

from importlib.resources import files
from pathlib import Path

import yaml

from learnharness.model.topics import Course, KnowledgeType, QuestionType, Topic
from learnharness.store.kb import course_from_map, find_kb_map


def _packaged_dir():
    return files("learnharness").joinpath("resources", "courses")


def parse_course(text: str) -> Course:
    data = yaml.safe_load(text)
    topics: dict[str, Topic] = {}
    for t in data.get("topics", []):
        if t["id"] in topics:
            raise ValueError(f"duplicate topic id {t['id']!r}")
        topics[t["id"]] = Topic(
            id=t["id"],
            title=t["title"],
            kind=KnowledgeType(t["kind"]),
            prereqs=tuple(t.get("prereqs", []) or []),
            summary=(t.get("summary") or "").strip(),
            sources=tuple(t.get("sources", []) or []),
            question_types=tuple(
                QuestionType(id=q["id"], description=(q.get("description") or "").strip())
                for q in t.get("question_types", []) or []
            ),
        )
    course = Course(id=data["id"], title=data["title"], topics=topics)
    course.validate()
    return course


def load_course(course_id: str, vault: Path | None = None) -> Course:
    kb_map = find_kb_map(course_id, vault)
    if kb_map is not None:
        return course_from_map(kb_map)
    if vault is not None:
        local = vault / "courses" / f"{course_id}.yaml"
        if local.exists():
            return parse_course(local.read_text(encoding="utf-8"))
    packaged = _packaged_dir().joinpath(f"{course_id}.yaml")
    if not packaged.is_file():
        raise FileNotFoundError(
            f"no course {course_id!r} (looked in vault knowledge/, vault courses/ and packaged courses)"
        )
    return parse_course(packaged.read_text(encoding="utf-8"))


def list_courses(vault: Path | None = None) -> list[str]:
    ids = {p.name[:-5] for p in _packaged_dir().iterdir() if p.name.endswith(".yaml")}
    if vault is not None and (vault / "knowledge").is_dir():
        ids |= {p.stem for p in (vault / "knowledge").glob("*.yaml")}
    if vault is not None and (vault / "courses").is_dir():
        ids |= {p.stem for p in (vault / "courses").glob("*.yaml")}
    return sorted(ids)
