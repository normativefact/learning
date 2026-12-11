"""TutorService: the engine's public API. One method per MCP tool.

This file holds the loop's first half (status, next, register_item). The rest:
  cf. submit.py  for submit (check, grade, advance, feedback)
  cf. assist.py  for hint, skip, dispute
Every return value is a plain dict, read by the session agent via MCP.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from learnharness.checking.parsing import to_expr
from learnharness.engine import assist, submit
from learnharness.engine.errors import TutorError
from learnharness.engine.session import Phase, SessionState
from learnharness.model.activities import ActivityKind, ActivitySpec, AnswerKey, CheckSpec, Item
from learnharness.model.topics import Course
from learnharness.notes.render import item_section, note_header
from learnharness.pedagogy.briefs import render_brief
from learnharness.pedagogy.policy import next_activity
from learnharness.pedagogy.sequencing import next_topic
from learnharness.store.config import Config
from learnharness.store.notes_io import read_note, write_note
from learnharness.store.repo import StateRepo


def local_now() -> datetime:
    return datetime.now().astimezone()


class TutorService:
    def __init__(self, config: Config, course: Course, repo: StateRepo, runners: list, clock=local_now):
        self.config, self.course, self.repo, self.runners, self.clock = config, course, repo, runners, clock

    # ---- session state helpers (used by submit.py and assist.py too)
    def load_session(self) -> SessionState:
        return SessionState.from_dict(self.repo.load_session())

    def save_session(self, s: SessionState) -> None:
        self.repo.save_session(s.to_dict())

    def note_path_for_today(self) -> str:
        return f"{self.config.sessions_dir}/{self.clock().strftime('%Y-%m-%d')}.md"

    # ---- tools
    def status(self) -> dict:
        s, learner = self.load_session(), self.repo.load_learner(self.course.id)
        upcoming = next_topic(self.course, learner)
        topics = [
            {"topic": t.title, "id": t.id, "kind": t.kind.value, **_record_view(learner.record(t.id))}
            for t in self.course.ordered()
        ]
        return {
            "course": self.course.title,
            "phase": s.phase.value,
            "current_item": s.item_id,
            "next_topic": upcoming.title if upcoming else None,
            "topics": topics,
        }

    def next(self) -> dict:
        s = self.load_session()
        s.require(Phase.IDLE, Phase.AWAITING_ITEM, action="start a new activity")
        if s.phase is Phase.AWAITING_ITEM:
            return {**s.pending_spec, "note": "This activity was already issued and is still waiting to be written."}
        learner = self.repo.load_learner(self.course.id)
        topic = next_topic(self.course, learner)
        if topic is None:
            return {"done": True, "message": "Every topic in this course is mastered."}
        kind, fade = next_activity(learner.record(topic.id), topic, self.config.diagnose_new_topics)
        context = assist.consolidation_context(self, topic.id) if kind is ActivityKind.CONSOLIDATION else {}
        prereqs = [self.course.topic(p).title for p in topic.prereqs]
        spec = ActivitySpec(kind, topic.id, topic.title, fade, render_brief(kind, topic, fade, prereqs, context), context)
        s.phase, s.pending_spec = Phase.AWAITING_ITEM, spec.to_dict()
        self.save_session(s)
        self.repo.save_learner(learner)
        return {**spec.to_dict(), "next_step": "Write the content as the brief says, then call tutor_register_item."}

    def register_item(
        self,
        content_md: str,
        reference_solution: str,
        rubric: str = "",
        final_answer: str | None = None,
        check_type: str = "none",
        tolerance: float | None = None,
        hints: list[str] | None = None,
    ) -> dict:
        s = self.load_session()
        s.require(Phase.AWAITING_ITEM, action="register an item")
        spec = ActivitySpec.from_dict(s.pending_spec)
        check = _validate_item(spec, content_md, reference_solution, rubric, final_answer, check_type, tolerance)
        now = self.clock()
        item = Item(
            id=uuid.uuid4().hex[:8], kind=spec.kind, topic_id=spec.topic_id, fade_level=spec.fade_level,
            content_md=content_md, note_path=self.note_path_for_today(), created_at=now.isoformat(),
            hints=list(hints or []),
        )
        self.repo.save_item(item, AnswerKey(item.id, reference_solution, rubric, check))
        text = read_note(self.config.vault, item.note_path) or note_header(now.strftime("%Y-%m-%d"))
        write_note(self.config.vault, item.note_path, text + item_section(item, spec.topic_title, now.strftime("%H:%M")))
        s.phase, s.pending_spec, s.item_id, s.hints_given = Phase.AWAITING_ANSWER, None, item.id, 0
        self.save_session(s)
        return {
            "item_id": item.id,
            "note": item.note_path,
            "next_step": (
                f"Tell the learner the activity is in {item.note_path} in Obsidian and to answer under "
                "'Your answer'. Do not repeat the content in chat. When they say they are done, call tutor_submit."
            ),
        }

    # ---- delegated tools
    def submit(self) -> dict:
        return submit.submit_current(self)

    def hint(self) -> dict:
        return assist.give_hint(self)

    def skip(self, reason: str = "") -> dict:
        return assist.skip_current(self, reason)

    def dispute(self, reason: str) -> dict:
        return assist.dispute_last(self, reason)


def _record_view(r) -> dict:
    return {"stage": r.stage.value, "mode": r.mode.value, "mastery": round(r.mastery, 2), "fade_level": r.fade_level}


def _validate_item(spec, content_md, reference_solution, rubric, final_answer, check_type, tolerance) -> CheckSpec:
    if not content_md.strip():
        raise TutorError("content_md is empty.")
    if not reference_solution.strip():
        raise TutorError("reference_solution is required.")
    if spec.graded and not rubric.strip():
        raise TutorError("rubric is required for graded activities.")
    ref = reference_solution.strip()
    if len(ref) > 40 and ref in content_md:
        raise TutorError("content_md contains the reference solution. Remove it; the learner must not see it.")
    if check_type not in ("none", "symbolic", "numeric"):
        raise TutorError("check_type must be 'none', 'symbolic' or 'numeric'.")
    if check_type != "none":
        if not final_answer:
            raise TutorError(f"check_type '{check_type}' needs final_answer.")
        try:
            to_expr(final_answer)
        except ValueError as exc:
            raise TutorError(f"final_answer is not valid sympy syntax: {exc}") from exc
    return CheckSpec(type=check_type, answer=final_answer if check_type != "none" else None, tolerance=tolerance)
