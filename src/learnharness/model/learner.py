"""What the learner knows, recorded separately for each topic.

Expertise is tracked per topic, not per person: the expertise reversal effect
applies to each topic on its own. Pure data with dict round-tripping.
cf. pedagogy/progression.py for how a record moves between stages.
cf. store/repo.py for where the model is saved.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum


class Mode(str, Enum):
    BEGINNER = "beginner"  # guided: explicit instruction, worked examples, fading
    EXPERT = "expert"      # open-ended problems, no worked examples


class Stage(str, Enum):
    """Where a topic stands on the beginner path. cf. pedagogy/progression.py."""

    NEW = "new"                  # never seen: next is a short diagnostic
    PRETEST = "pretest"          # facts: guess before being told
    EXPLAIN = "explain"          # facts: explicit statement + immediate recall
    EXPLORE = "explore"          # concepts: productive-failure task
    CONSOLIDATE = "consolidate"  # concepts: standard solution built from the learner's attempt
    EXAMPLE = "example"          # worked example with self-explanation prompts
    PRACTICE = "practice"        # faded problems, then full problems
    ANALYSIS = "analysis"        # analysis-tier question once the parts are secure
    MASTERED = "mastered"


@dataclass
class TopicRecord:
    topic_id: str
    stage: Stage = Stage.NEW
    mode: Mode = Mode.BEGINNER
    mastery: float = 0.0     # 0..1, a moving average of graded scores
    fade_level: int = 0      # 0 = full worked example ... pedagogy.fading.MAX_FADE = full problem
    attempts: int = 0
    graded_attempts: int = 0
    last_seen: str | None = None
    tier: int = 0             # kb resolution tier index; 0 for non-kb courses

    def to_dict(self) -> dict:
        d = asdict(self)
        d["stage"] = self.stage.value
        d["mode"] = self.mode.value
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "TopicRecord":
        d = dict(d)
        d["stage"] = Stage(d.get("stage", "new"))
        d["mode"] = Mode(d.get("mode", "beginner"))
        d.setdefault("tier", 0)
        return cls(**d)


@dataclass
class LearnerModel:
    course_id: str
    records: dict[str, TopicRecord] = field(default_factory=dict)

    def record(self, topic_id: str) -> TopicRecord:
        """Return the record for a topic, creating a NEW one if missing."""
        if topic_id not in self.records:
            self.records[topic_id] = TopicRecord(topic_id=topic_id)
        return self.records[topic_id]

    def to_dict(self) -> dict:
        return {
            "course_id": self.course_id,
            "records": {k: r.to_dict() for k, r in self.records.items()},
        }

    @classmethod
    def from_dict(cls, d: dict) -> "LearnerModel":
        return cls(
            course_id=d["course_id"],
            records={k: TopicRecord.from_dict(v) for k, v in d.get("records", {}).items()},
        )
