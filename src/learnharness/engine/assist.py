"""Side tools around the main loop: hints, skipping, disputes, and the context
consolidation needs.

cf. service.py (main loop) and submit.py (grading).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from learnharness.checking.dispatch import run_check
from learnharness.engine.errors import TutorError
from learnharness.engine.session import Phase
from learnharness.grading.grader import grade_answer
from learnharness.model.activities import ActivityKind
from learnharness.model.grades import Attempt
from learnharness.notes.parse import extract_answer, extract_final_answer
from learnharness.notes.render import insert_after_answer, reveal_block
from learnharness.store.notes_io import read_note, write_note

if TYPE_CHECKING:
    from learnharness.engine.service import TutorService

# A second opinion this far from the first marks the item for human review.
DISAGREEMENT = 0.3


def consolidation_context(svc: "TutorService", topic_id: str) -> dict:
    """The learner's productive-failure attempt, for the consolidation brief."""
    pf = svc.repo.attempts(topic_id=topic_id, kind=ActivityKind.PRODUCTIVE_FAILURE.value)
    if not pf:
        return {"prior_item": "(none: the exploration was skipped)", "prior_attempt": "(none)"}
    last = pf[-1]
    return {"prior_item": svc.repo.load_item(last.item_id).content_md, "prior_attempt": last.answer_text}


def give_hint(svc: "TutorService") -> dict:
    s = svc.load_session()
    s.require(Phase.AWAITING_ANSWER, action="give a hint")
    item = svc.repo.load_item(s.item_id)
    note = read_note(svc.config.vault, item.note_path)
    if not extract_answer(note, item.id):
        return {"hint": None, "message": "Hints unlock after an attempt. Ask the learner to write what they have so far."}
    if s.hints_given >= len(item.hints):
        return {"hint": None, "message": "No hints left for this item. The learner can submit what they have."}
    hint = item.hints[s.hints_given]
    s.hints_given += 1
    svc.save_session(s)
    write_note(svc.config.vault, item.note_path,
               insert_after_answer(note, item.id, reveal_block(f"Hint {s.hints_given}", hint)))
    return {"hint": hint, "hints_used": s.hints_given, "message": "The hint is also in the note."}


def skip_current(svc: "TutorService", reason: str = "") -> dict:
    s = svc.load_session()
    s.require(Phase.AWAITING_ITEM, Phase.AWAITING_ANSWER, action="skip")
    if s.phase is Phase.AWAITING_ANSWER:
        item = svc.repo.load_item(s.item_id)
        svc.repo.append_attempt(Attempt(item.id, item.topic_id, item.kind.value,
                                        f"(skipped) {reason}".strip(), svc.clock().isoformat()))
    s.to_idle()
    svc.save_session(s)
    return {"status": "skipped", "next_step": "Call tutor_next when the learner is ready."}


def dispute_last(svc: "TutorService", reason: str) -> dict:
    """Log a contested grade and ask the other graders for a second opinion.

    v0 records disputes for calibration; it does not change the learner record.
    """
    s = svc.load_session()
    if not s.last_graded_item:
        raise TutorError("There is no graded item to dispute yet.")
    item, key = svc.repo.load_item(s.last_graded_item), svc.repo.load_key(s.last_graded_item)
    attempts = [a for a in svc.repo.attempts(topic_id=item.topic_id) if a.item_id == item.id and a.grade]
    if not attempts:
        raise TutorError("The last graded attempt could not be found.")
    first = attempts[-1]
    others = [r for r in svc.runners if r.name != first.grade.grader]
    second = None
    if others:
        mech = run_check(key.check, extract_final_answer(first.answer_text))
        second = grade_answer(others, item.kind.value, item.content_md, key.reference_solution, key.rubric,
                              first.answer_text, mech)
    needs_review = second is None or second.verdict == "ungraded" or abs(second.score - first.grade.score) >= DISAGREEMENT
    svc.repo.append_dispute({
        "item_id": item.id, "at": svc.clock().isoformat(), "reason": reason,
        "first": first.grade.to_dict(), "second": second.to_dict() if second else None,
        "needs_human_review": needs_review,
    })
    return {
        "first_grade": {"score": first.grade.score, "by": first.grade.grader},
        "second_grade": {"score": second.score, "by": second.grader, "feedback": second.feedback} if second else None,
        "needs_human_review": needs_review,
        "message": "Dispute logged for calibration. v0 does not change the learner's record.",
    }
