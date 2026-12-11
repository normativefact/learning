"""syllabus.md: a readable table of the course, then the question bank per topic.

The bank lists question, tier and source link only; mark schemes stay in the
state dir (answers must not sit in the vault). cf. init.py.
"""

from __future__ import annotations

from learnharness.model.sources import BankEntry
from learnharness.model.topics import Course


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


def render_syllabus(course: Course, bank: list[BankEntry] | None) -> str:
    out = [f"# {course.title}\n",
           "| id | title | kind | prerequisites | question types |", "| --- | --- | --- | --- | --- |"]
    for t in course.ordered():
        out.append("| " + " | ".join(_cell(c) for c in (
            t.id, t.title, t.kind.value, ", ".join(t.prereqs) or "-",
            ", ".join(q.id for q in t.question_types) or "-")) + " |")
    if bank is not None:
        out.append("\n# Question bank\n")
        for t in course.ordered():
            entries = [e for e in bank if e.topic_id == t.id]
            if not entries:
                continue
            out.append(f"## {t.title} (`{t.id}`)\n")
            for e in entries:
                src = e.sources[0] if e.sources else None
                link = f"[{src.title or src.url}]({src.url})" if src else "no source"
                question = "\n".join(f"> {ln}" if ln else ">" for ln in e.question.strip().splitlines())
                out.append(f"{question}\n\nTier {e.tier} · {link}\n")
    return "\n".join(out).rstrip() + "\n"
