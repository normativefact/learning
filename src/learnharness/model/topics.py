"""Topics (knowledge components) and the course graph that links them.

Pure data. Loading a course from YAML lives in store/courses.py.
cf. pedagogy/sequencing.py for how the graph is walked to pick the next topic.
cf. pedagogy/progression.py for how a topic's KnowledgeType sets its stages.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class KnowledgeType(str, Enum):
    """What kind of knowledge a topic is. Decides the beginner sequence.

    FACT       few interacting elements: definitions, notation, named results.
    CONCEPT    why and when something holds; where productive failure applies.
    PROCEDURE  how to carry out a method; taught by fading worked examples.
    """

    FACT = "fact"
    CONCEPT = "concept"
    PROCEDURE = "procedure"


@dataclass(frozen=True)
class QuestionType:
    """A kind of question the topic is tested with, e.g. "conditional probability from a table"."""

    id: str
    description: str = ""


@dataclass(frozen=True)
class Topic:
    id: str
    title: str
    kind: KnowledgeType
    prereqs: tuple[str, ...] = ()
    summary: str = ""
    sources: tuple[str, ...] = ()
    question_types: tuple[QuestionType, ...] = ()


@dataclass
class Course:
    """A set of topics. Dict order is the suggested teaching order."""

    id: str
    title: str
    topics: dict[str, Topic] = field(default_factory=dict)

    def topic(self, topic_id: str) -> Topic:
        try:
            return self.topics[topic_id]
        except KeyError:
            raise KeyError(f"unknown topic {topic_id!r} in course {self.id!r}") from None

    def ordered(self) -> list[Topic]:
        return list(self.topics.values())

    def validate(self) -> None:
        """Raise ValueError on unknown prerequisites or a prerequisite cycle."""
        for t in self.topics.values():
            for p in t.prereqs:
                if p not in self.topics:
                    raise ValueError(f"topic {t.id!r} lists unknown prerequisite {p!r}")
        state: dict[str, int] = {}  # 1 = visiting, 2 = done

        def visit(tid: str, path: list[str]) -> None:
            if state.get(tid) == 2:
                return
            if state.get(tid) == 1:
                raise ValueError("prerequisite cycle: " + " -> ".join(path + [tid]))
            state[tid] = 1
            for p in self.topics[tid].prereqs:
                visit(p, path + [tid])
            state[tid] = 2

        for tid in self.topics:
            visit(tid, [])
