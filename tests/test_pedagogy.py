from learnharness.model.activities import ActivityKind as K
from learnharness.model.learner import LearnerModel, Mode, Stage, TopicRecord
from learnharness.model.topics import Course, KnowledgeType, Topic
from learnharness.pedagogy.fading import next_fade
from learnharness.pedagogy.policy import next_activity
from learnharness.pedagogy.progression import advance
from learnharness.pedagogy.sequencing import next_topic
from learnharness.pedagogy.thresholds import MAX_FADE

CONCEPT = Topic("c", "Concept", KnowledgeType.CONCEPT)
PROC = Topic("p", "Procedure", KnowledgeType.PROCEDURE)
FACT = Topic("f", "Fact", KnowledgeType.FACT)


def walk(topic, scores):
    """Run the policy/progression loop with a fixed score per activity kind."""
    r, kinds = TopicRecord(topic.id), []
    for _ in range(30):
        nxt = next_activity(r, topic)
        if nxt is None:
            return kinds
        kind, _ = nxt
        kinds.append(kind)
        score = None if kind in (K.PRETEST, K.PRODUCTIVE_FAILURE) else scores.get(kind, 1.0)
        advance(r, topic, kind, score)
    raise AssertionError("did not finish: " + str(kinds))


def test_concept_path_starts_with_productive_failure_then_consolidation():
    kinds = walk(CONCEPT, {K.DIAGNOSTIC: 0.0})
    assert kinds[:5] == [K.DIAGNOSTIC, K.PRODUCTIVE_FAILURE, K.CONSOLIDATION, K.WORKED_EXAMPLE, K.PRACTICE]
    assert kinds[-1] is K.ANALYSIS


def test_procedure_path_fades_to_full_problems():
    r = TopicRecord("p")
    advance(r, PROC, K.DIAGNOSTIC, 0.0)
    assert next_activity(r, PROC) == (K.WORKED_EXAMPLE, 0)
    advance(r, PROC, K.WORKED_EXAMPLE, 1.0)
    fades = []
    while r.stage is Stage.PRACTICE:
        kind, fade = next_activity(r, PROC)
        fades.append(fade)
        advance(r, PROC, kind, 1.0)
    assert fades[:3] == [1, 2, 3] and r.stage is Stage.ANALYSIS


def test_fact_path_is_pretest_then_explanation():
    assert walk(FACT, {K.DIAGNOSTIC: 0.0}) == [K.DIAGNOSTIC, K.PRETEST, K.EXPLANATION]


def test_strong_diagnostic_switches_to_expert_and_weak_open_problem_demotes():
    r = TopicRecord("p")
    advance(r, PROC, K.DIAGNOSTIC, 1.0)
    assert r.mode is Mode.EXPERT and next_activity(r, PROC) == (K.OPEN_PROBLEM, MAX_FADE)
    advance(r, PROC, K.OPEN_PROBLEM, 0.2)
    assert r.mode is Mode.BEGINNER and r.stage is Stage.EXAMPLE


def test_expert_masters_after_strong_open_problems():
    assert walk(PROC, {}) == [K.DIAGNOSTIC, K.OPEN_PROBLEM]


def test_no_diagnostic_when_disabled():
    assert next_activity(TopicRecord("c"), CONCEPT, diagnose_new=False) == (K.PRODUCTIVE_FAILURE, 0)


def test_fading_moves_with_score():
    assert next_fade(1, 0.9) == 2
    assert next_fade(MAX_FADE, 0.9) == MAX_FADE
    assert next_fade(2, 0.2) == 1
    assert next_fade(1, 0.2) == 1
    assert next_fade(2, 0.6) == 2


def test_sequencing_respects_prereqs_and_continues_in_progress():
    course = Course("x", "X", {
        "a": Topic("a", "A", KnowledgeType.FACT),
        "b": Topic("b", "B", KnowledgeType.FACT, prereqs=("a",)),
        "c": Topic("c", "C", KnowledgeType.FACT),
    })
    learner = LearnerModel("x")
    assert next_topic(course, learner).id == "a"
    learner.record("c").stage = Stage.EXPLAIN
    assert next_topic(course, learner).id == "c"
    learner.record("c").stage = Stage.MASTERED
    learner.record("a").stage = Stage.MASTERED
    assert next_topic(course, learner).id == "b"
