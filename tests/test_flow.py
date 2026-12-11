"""End-to-end through TutorService with a temporary vault and the mock grader."""

import pytest

from conftest import register, write_answer
from learnharness.engine.errors import PhaseError, TutorError
from learnharness.store.courses import load_course


def test_full_loop_writes_note_hides_key_and_advances(svc):
    spec = svc.next()
    assert spec["kind"] == "diagnostic" and spec["topic_id"] == "outcomes-events"
    assert "tutor_register_item" in spec["brief"]
    out = register(svc, final_answer=None, check_type="none")
    note_path = svc.config.vault / out["note"]
    note = note_path.read_text()
    assert "Compute $P(A)$" in note and "six equally likely" not in note  # key stays out of the vault
    assert not str(svc.config.state_dir).startswith(str(svc.config.vault))

    with pytest.raises(PhaseError):
        svc.next()  # cannot skip ahead while an answer is pending
    assert svc.submit()["status"] == "empty"

    write_answer(svc, "I don't know")
    res = svc.submit()
    assert res["status"] == "graded" and res["topic_stage"] == "explore"  # mock 0.7 < expert bar
    assert "[!warning] Score 0.70" in note_path.read_text()
    assert svc.next()["kind"] == "productive_failure"


def test_productive_failure_attempt_feeds_consolidation(svc):
    svc.next(); register(svc, final_answer=None, check_type="none"); write_answer(svc, "?"); svc.submit()
    assert svc.next()["kind"] == "productive_failure"
    register(svc, rubric="", final_answer=None, check_type="none")
    write_answer(svc, "Approach 1: count. Approach 2: ratio.")
    assert svc.submit()["status"] == "recorded"
    spec = svc.next()
    assert spec["kind"] == "consolidation"
    assert "Approach 2: ratio." in spec["brief"]


def test_code_check_drives_mock_grade_and_reveals_solution(svc):
    svc.next(); register(svc, final_answer=None, check_type="none"); write_answer(svc, "?"); svc.submit()
    svc.next(); register(svc, rubric="", final_answer=None, check_type="none"); write_answer(svc, "x"); svc.submit()
    svc.next()  # consolidation
    register(svc)
    write_answer(svc, "Six faces.\nFinal answer: 2/12")
    res = svc.submit()
    assert res["score"] == 1.0 and res["topic_stage"] == "example"
    assert "Worked solution" in (svc.config.vault / svc.repo.load_item(svc.load_session().last_graded_item).note_path).read_text()


def test_hints_unlock_after_attempt_and_run_out(svc):
    svc.next(); register(svc)
    assert svc.hint()["hint"] is None
    write_answer(svc, "my attempt")
    assert svc.hint()["hint"] == "Count the outcomes."
    assert svc.hint()["hint"] == "One face out of six."
    assert svc.hint()["hint"] is None


def test_register_validation(svc):
    with pytest.raises(PhaseError):
        register(svc)
    svc.next()
    with pytest.raises(TutorError, match="rubric"):
        register(svc, rubric="")
    with pytest.raises(TutorError, match="reference solution"):
        register(svc, content_md="Q. The answer is 1/6 because there are six equally likely faces.")
    with pytest.raises(TutorError, match="sympy"):
        register(svc, final_answer="1/6 )(")


def test_skip_and_dispute(svc):
    svc.next(); register(svc)
    assert svc.skip("not now")["status"] == "skipped"
    assert svc.load_session().phase.value == "idle"
    with pytest.raises(TutorError):
        svc.dispute("no graded item yet")
    svc.next(); register(svc); write_answer(svc, "Final answer: 1/5"); svc.submit()
    d = svc.dispute("I think it's right")
    assert d["second_grade"] is None and d["needs_human_review"]  # only one grader configured
    assert svc.repo.paths.disputes.exists()


def test_packaged_course_is_valid_and_status_lists_it(svc):
    course = load_course("intro-probability")
    st = svc.status()
    assert len(st["topics"]) == len(course.topics) and st["phase"] == "idle"
