"""How a topic record moves between stages after an activity.

Beginner paths, by knowledge type (cf. docs/DESIGN.md for the evidence):
  fact       PRETEST -> EXPLAIN -> MASTERED (spaced review then belongs to Anki)
  concept    EXPLORE -> CONSOLIDATE -> EXAMPLE -> PRACTICE -> ANALYSIS -> MASTERED
  procedure  EXAMPLE -> PRACTICE -> ANALYSIS -> MASTERED
A NEW topic first gets a DIAGNOSTIC; a strong answer switches it to expert
mode, where only OPEN_PROBLEMs are set. A weak open problem demotes it.

cf. policy.py for the activity each stage produces; thresholds.py for numbers.
"""

from __future__ import annotations

from learnharness.model.activities import ActivityKind as K
from learnharness.model.learner import Mode, Stage, TopicRecord
from learnharness.model.topics import KnowledgeType, Topic
from learnharness.pedagogy import thresholds as T
from learnharness.pedagogy.fading import next_fade


def first_beginner_stage(kind: KnowledgeType) -> Stage:
    return {
        KnowledgeType.FACT: Stage.PRETEST,
        KnowledgeType.CONCEPT: Stage.EXPLORE,
        KnowledgeType.PROCEDURE: Stage.EXAMPLE,
    }[kind]


def effective_score(score: float, hints_used: int) -> float:
    return max(0.0, score * (1 - T.HINT_PENALTY * hints_used))


def update_mastery(old: float, score: float) -> float:
    return (1 - T.MASTERY_ALPHA) * old + T.MASTERY_ALPHA * score


def advance(
    record: TopicRecord,
    topic: Topic,
    kind: K,
    score: float | None,
    hints_used: int = 0,
    now: str | None = None,
) -> TopicRecord:
    """Update `record` in place after an activity and return it.

    `score` is None for ungraded kinds (PRETEST, PRODUCTIVE_FAILURE).
    """
    record.attempts += 1
    record.last_seen = now
    if score is not None:
        record.graded_attempts += 1
        if kind is not K.DIAGNOSTIC:
            record.mastery = update_mastery(record.mastery, effective_score(score, hints_used))

    if kind is K.DIAGNOSTIC:
        _after_diagnostic(record, topic, score or 0.0)
    elif kind is K.PRETEST:
        record.stage = Stage.EXPLAIN
    elif kind is K.EXPLANATION:
        if score is not None and score >= T.PASS_SCORE:
            record.stage = Stage.MASTERED
    elif kind is K.PRODUCTIVE_FAILURE:
        record.stage = Stage.CONSOLIDATE
    elif kind is K.CONSOLIDATION:
        record.stage, record.fade_level = Stage.EXAMPLE, 0
    elif kind is K.WORKED_EXAMPLE:
        if score is not None and score >= T.PASS_SCORE:
            record.stage, record.fade_level = Stage.PRACTICE, 1
    elif kind is K.PRACTICE:
        record.fade_level = next_fade(record.fade_level, score or 0.0)
        if record.fade_level >= T.MAX_FADE and record.mastery >= T.MASTERY_THRESHOLD:
            record.stage = Stage.ANALYSIS
    elif kind is K.ANALYSIS:
        if score is not None and score >= T.PASS_SCORE:
            record.stage = Stage.MASTERED
        else:
            record.stage, record.fade_level = Stage.PRACTICE, T.MAX_FADE
    elif kind is K.OPEN_PROBLEM:
        _after_open_problem(record, topic, score or 0.0)
    return record


def _after_diagnostic(record: TopicRecord, topic: Topic, score: float) -> None:
    if score >= T.EXPERT_DIAGNOSTIC_SCORE:
        record.mode = Mode.EXPERT
        record.mastery = score
        record.stage, record.fade_level = Stage.PRACTICE, T.MAX_FADE
    else:
        record.mode = Mode.BEGINNER
        record.stage, record.fade_level = first_beginner_stage(topic.kind), 0


def _after_open_problem(record: TopicRecord, topic: Topic, score: float) -> None:
    if score < T.DEMOTE_SCORE:
        record.mode = Mode.BEGINNER
        record.stage = Stage.EXPLAIN if topic.kind is KnowledgeType.FACT else Stage.EXAMPLE
        record.fade_level = 0
    elif record.mastery >= T.MASTERY_THRESHOLD and record.graded_attempts >= T.MIN_GRADED_FOR_MASTERY:
        record.stage = Stage.MASTERED
