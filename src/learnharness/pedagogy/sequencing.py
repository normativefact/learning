"""Which topic comes next.

Rule: a topic is unlocked when all its prerequisites are MASTERED. Continue a
topic already in progress before starting a new one; otherwise take the first
unlocked new topic in course order.
Not yet: interleaving and review of mastered topics (planned via Anki).
cf. policy.py for the activity within the chosen topic.
"""

from __future__ import annotations

from learnharness.model.learner import LearnerModel, Stage
from learnharness.model.topics import Course, Topic


def is_unlocked(course: Course, learner: LearnerModel, topic: Topic) -> bool:
    return all(learner.record(p).stage is Stage.MASTERED for p in topic.prereqs)


def next_topic(course: Course, learner: LearnerModel) -> Topic | None:
    candidates = [
        t for t in course.ordered()
        if learner.record(t.id).stage is not Stage.MASTERED and is_unlocked(course, learner, t)
    ]
    for t in candidates:
        if learner.record(t.id).stage is not Stage.NEW:
            return t
    return candidates[0] if candidates else None
