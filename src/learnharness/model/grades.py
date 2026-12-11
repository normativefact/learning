"""Results: code-based checks, grades, and logged attempts.

cf. checking/ for how MechanicalResult is produced.
cf. grading/ for how Grade is produced.
cf. store/repo.py for the attempts log.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class MechanicalResult:
    """Outcome of checking the final answer by code."""

    checked: bool         # False when no check applied or no final answer was given
    correct: bool | None  # None when not checked
    detail: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Grade:
    score: float                 # 0..1
    verdict: str                 # "correct" | "partial" | "incorrect" | "ungraded"
    feedback: str
    first_error: str | None = None
    misconceptions: list[str] = field(default_factory=list)
    grader: str = ""             # which runner produced it, e.g. "codex" or "mechanical"
    mechanical: dict | None = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Grade":
        return cls(**d)


@dataclass
class Attempt:
    item_id: str
    topic_id: str
    kind: str
    answer_text: str
    submitted_at: str
    hints_used: int = 0
    grade: Grade | None = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["grade"] = self.grade.to_dict() if self.grade else None
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Attempt":
        d = dict(d)
        d["grade"] = Grade.from_dict(d["grade"]) if d.get("grade") else None
        return cls(**d)
