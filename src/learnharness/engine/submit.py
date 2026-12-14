"""The submit flow: the second half of the loop.

1. Read the learner's answer from the note (cf. notes/parse.py).
2. Ungraded kinds (pretest, productive failure): record it; reveal or acknowledge.
3. Graded kinds: code check (cf. checking/dispatch.py), then the LLM grader
   (cf. grading/grader.py). An "ungraded" result leaves the item open.
4. Advance the topic record (cf. pedagogy/progression.py), log the attempt,
   write feedback under the answer, and return to IDLE.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from learnharness.checking.dispatch import run_check
from learnharness.engine.errors import TutorError
from learnharness.engine.session import Phase
from learnharness.grading.grader import grade_answer
from learnharness.model.activities import ActivityKind as K
from learnharness.model.activities import UNGRADED_KINDS
from learnharness.model.grades import Attempt
from learnharness.notes.parse import extract_answer, extract_final_answer
from learnharness.notes.render import grade_block, insert_after_answer, message_block, reveal_block
from learnharness.pedagogy.progression import advance
from learnharness.pedagogy.tiers import advance_tier
from learnharness.store.kb import check_view_for, find_kb_map, tier_advance_info
from learnharness.store.notes_io import read_note, write_note

if TYPE_CHECKING:
    from learnharness.engine.service import TutorService

PF_ACK = (
    "Your approaches are saved. The next activity builds the standard method "
    "from what you tried, so there is nothing more to do here."
)


def submit_current(svc: "TutorService") -> dict:
    s = svc.load_session()
    s.require(Phase.AWAITING_ANSWER, action="submit")
    item, key = svc.repo.load_item(s.item_id), svc.repo.load_key(s.item_id)
    vault = svc.config.vault
    note = read_note(vault, item.note_path)
    answer = extract_answer(note, item.id)
    if answer is None:
        raise TutorError(
            f"The answer markers for item {item.id} are missing from {item.note_path}. "
            "Ask the learner to restore them or call tutor_skip."
        )
    if not answer:
        return {"status": "empty", "message": f"The answer area in {item.note_path} is empty. Ask the learner to write an answer first."}

    blocks: list[str] = []
    grade = None
    if item.kind in UNGRADED_KINDS:
        if item.kind is K.PRETEST:
            blocks.append(reveal_block("Answers", key.reference_solution))
        else:
            blocks.append(message_block(PF_ACK))
    else:
        mechanical = run_check(key.check, extract_final_answer(answer))
        grade = grade_answer(svc.runners, item.kind.value, item.content_md, key.reference_solution, key.rubric, answer, mechanical)
        if grade.verdict == "ungraded":
            return {"status": "ungraded", "message": grade.feedback}
        blocks.append(grade_block(grade))
        if item.kind is not K.DIAGNOSTIC:
            blocks.append(reveal_block("Worked solution (open after reading the feedback)", key.reference_solution, folded=True))

    now = svc.clock().isoformat()
    topic = svc.course.topic(item.topic_id)
    learner = svc.repo.load_learner(svc.course.id)
    record = advance(learner.record(topic.id), topic, item.kind, grade.score if grade else None, s.hints_given, now)
    if grade is not None and item.probe_id:
        kb_map = getattr(svc, "kb_map", None) or find_kb_map(svc.course.id, svc.config.vault)
        info = tier_advance_info(kb_map, topic.id, record.tier)
        if info is not None:
            bridge_property, max_tier = info
            probe = check_view_for(kb_map, topic.id, item.probe_id)
            advance_tier(
                record,
                bridge_property=bridge_property,
                probe_properties=probe.properties if probe is not None else (),
                score=grade.score,
                max_tier=max_tier,
            )
    svc.repo.save_learner(learner)
    svc.repo.append_attempt(Attempt(item.id, item.topic_id, item.kind.value, answer, now, s.hints_given, grade))

    note = read_note(vault, item.note_path)  # re-read: the learner may have kept typing
    for block in reversed(blocks):
        note = insert_after_answer(note, item.id, block)
    write_note(vault, item.note_path, note)

    s.to_idle()
    if grade:
        s.last_graded_item = item.id
    svc.save_session(s)
    result = {
        "status": "graded" if grade else "recorded",
        "topic": topic.title,
        "topic_stage": record.stage.value,
        "mode": record.mode.value,
        "mastery": round(record.mastery, 2),
        "topic_tier": record.tier,
        "next_step": f"Feedback is in {item.note_path}. Tell the learner in one line, then call tutor_next.",
    }
    if grade:
        result.update(score=grade.score, verdict=grade.verdict, graded_by=grade.grader)
    return result
