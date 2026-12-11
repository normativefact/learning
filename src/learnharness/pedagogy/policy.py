"""Which activity a topic gets next, from its record. Pure; never mutates.

cf. progression.py for how the record changes after the activity is done.
"""

from __future__ import annotations

from learnharness.model.activities import ActivityKind as K
from learnharness.model.learner import Mode, Stage, TopicRecord
from learnharness.model.topics import Topic
from learnharness.pedagogy.progression import first_beginner_stage
from learnharness.pedagogy.thresholds import MAX_FADE

_STAGE_TO_KIND = {
    Stage.PRETEST: K.PRETEST,
    Stage.EXPLAIN: K.EXPLANATION,
    Stage.EXPLORE: K.PRODUCTIVE_FAILURE,
    Stage.CONSOLIDATE: K.CONSOLIDATION,
    Stage.EXAMPLE: K.WORKED_EXAMPLE,
    Stage.PRACTICE: K.PRACTICE,
    Stage.ANALYSIS: K.ANALYSIS,
}


def next_activity(record: TopicRecord, topic: Topic, diagnose_new: bool = True) -> tuple[K, int] | None:
    """Return (kind, fade_level) for the topic's next activity, or None if mastered."""
    if record.stage is Stage.MASTERED:
        return None
    if record.stage is Stage.NEW:
        if diagnose_new:
            return K.DIAGNOSTIC, 0
        stage = first_beginner_stage(topic.kind)
        return _STAGE_TO_KIND[stage], 0
    if record.mode is Mode.EXPERT:
        return K.OPEN_PROBLEM, MAX_FADE
    kind = _STAGE_TO_KIND[record.stage]
    fade = record.fade_level if kind is K.PRACTICE else 0
    return kind, fade
