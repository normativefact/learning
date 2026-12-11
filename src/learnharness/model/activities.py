"""Activities: what the engine asks for, and the items written to fill them.

ActivitySpec  the engine's order to the session agent: kind, topic, brief.
Item          the content the agent wrote for a spec, as shown to the learner.
AnswerKey     reference solution, rubric and check for an item. Stored apart
              from the vault so the learner never sees it. cf. store/repo.py.

cf. pedagogy/policy.py for which ActivityKind a topic gets next.
cf. pedagogy/briefs/ for the instructions sent with each kind.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum


class ActivityKind(str, Enum):
    DIAGNOSTIC = "diagnostic"                  # first-step check on a new topic
    PRETEST = "pretest"                        # guess first; answer revealed right after
    EXPLANATION = "explanation"                # explicit statement + immediate recall question
    PRODUCTIVE_FAILURE = "productive_failure"  # contrasting cases, several attempts, no grade
    CONSOLIDATION = "consolidation"            # standard solution built from the learner's attempts
    WORKED_EXAMPLE = "worked_example"          # full example with self-explanation prompts
    PRACTICE = "practice"                      # faded example or full problem (fade_level)
    ANALYSIS = "analysis"                      # analysis-tier question, last on the beginner path
    OPEN_PROBLEM = "open_problem"              # expert mode


# Kinds whose answers are recorded but not scored. cf. engine/submit.py.
UNGRADED_KINDS = frozenset({ActivityKind.PRETEST, ActivityKind.PRODUCTIVE_FAILURE})


@dataclass(frozen=True)
class ActivitySpec:
    kind: ActivityKind
    topic_id: str
    topic_title: str
    fade_level: int
    brief: str                       # rendered from pedagogy/briefs/<kind>.md
    context: dict = field(default_factory=dict)  # e.g. the learner's earlier attempt

    @property
    def graded(self) -> bool:
        return self.kind not in UNGRADED_KINDS

    def to_dict(self) -> dict:
        d = asdict(self)
        d["kind"] = self.kind.value
        d["graded"] = self.graded
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "ActivitySpec":
        d = {k: v for k, v in d.items() if k != "graded"}
        d["kind"] = ActivityKind(d["kind"])
        return cls(**d)


@dataclass(frozen=True)
class CheckSpec:
    """How to check a final answer by code. cf. checking/dispatch.py."""

    type: str = "none"          # "none" | "symbolic" | "numeric"
    answer: str | None = None   # expected final answer, e.g. "1/6" or "x**2 + 1"
    tolerance: float | None = None  # numeric only; relative tolerance

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict | None) -> "CheckSpec":
        return cls(**(d or {}))


@dataclass
class Item:
    id: str
    kind: ActivityKind
    topic_id: str
    fade_level: int
    content_md: str
    note_path: str              # relative to the vault
    created_at: str
    hints: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["kind"] = self.kind.value
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Item":
        d = dict(d)
        d["kind"] = ActivityKind(d["kind"])
        return cls(**d)


@dataclass
class AnswerKey:
    item_id: str
    reference_solution: str
    rubric: str
    check: CheckSpec = field(default_factory=CheckSpec)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["check"] = self.check.to_dict()
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "AnswerKey":
        d = dict(d)
        d["check"] = CheckSpec.from_dict(d.get("check"))
        return cls(**d)
