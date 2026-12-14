"""TutorService: the engine's public API. One method per MCP tool.

This file holds the loop's first half (status, next, register_item). The rest:
  cf. submit.py  for submit (check, grade, advance, feedback)
  cf. assist.py  for hint, skip, dispute
Every return value is a plain dict, read by the session agent via MCP.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from learnharness.engine import assist, oneshot, submit
from learnharness.engine.errors import TutorError
from learnharness.engine.session import Phase, SessionState
from learnharness.engine.validate import validate_item
from learnharness.model.activities import ActivityKind, ActivitySpec, AnswerKey, CheckSpec, Item
from learnharness.model.topics import Course
from learnharness.notes.render import item_section, note_header
from learnharness.pedagogy.briefs import render_brief
from learnharness.pedagogy.policy import next_activity
from learnharness.pedagogy.sequencing import next_topic
from learnharness.store.config import Config
from learnharness.store.kb import writer_view_for
from learnharness.store.notes_io import read_note, write_note
from learnharness.store.repo import StateRepo


def local_now() -> datetime:
    return datetime.now().astimezone()


class TutorService:
    def __init__(self, config: Config, course: Course, repo: StateRepo, runners: list, clock=local_now,
                 writer=None, checker=None, kb_map=None):
        self.config, self.course, self.repo, self.runners, self.clock = config, course, repo, runners, clock
        self.writer, self.checker = writer, checker  # item writer and check-script writer (one-shot mode)
        self.kb_map = kb_map  # KnowledgeMap when the course comes from kb, else None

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
            "generation": self.config.generation_mode,
            "topics": topics,
            **({"warnings": self.config.warnings} if self.config.warnings else {}),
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
        record = learner.record(topic.id)
        kind, fade = next_activity(record, topic, self.config.diagnose_new_topics)
        context = assist.consolidation_context(self, topic.id) if kind is ActivityKind.CONSOLIDATION else {}
        prereqs = [self.course.topic(p).title for p in topic.prereqs]
        tier_view = writer_view_for(self.kb_map, topic.id, record.tier)
        spec = ActivitySpec(
            kind, topic.id, topic.title, fade,
            render_brief(kind, topic, fade, prereqs, context, tier_view=tier_view), context,
        )
        s.phase, s.pending_spec = Phase.AWAITING_ITEM, spec.to_dict()
        self.save_session(s)
        self.repo.save_learner(learner)
        if self.config.generation_mode == "oneshot" and self.writer is not None:
            try:
                return oneshot.generate_and_register(self, spec, topic)
            except oneshot.GenerationError as exc:
                return {**spec.to_dict(), "fallback": "session", "next_step": (
                    f"The engine's writer failed ({exc}), so this activity falls back to session mode: "
                    "write the content as the brief says, then call tutor_register_item. Tell the learner about the fallback in one line."
                )}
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
        check = validate_item(spec, content_md, reference_solution, rubric, final_answer, check_type, tolerance)
        item = self.store_item(spec, s, content_md, reference_solution, rubric, check, list(hints or []))
        return {
            "item_id": item.id,
            "note": item.note_path,
            "next_step": (
                f"Tell the learner the activity is in {item.note_path} in Obsidian and to answer under "
                "'Your answer'. Do not repeat the content in chat. When they say they are done, call tutor_submit."
            ),
        }

    def store_item(self, spec: ActivitySpec, s: SessionState, content_md: str, reference_solution: str, rubric: str,
                   check: CheckSpec, hints: list[str], tags: dict | None = None, key_extra: dict | None = None) -> Item:
        """The one path by which an item reaches the learner's note (session and one-shot mode)."""
        now = self.clock()
        item = Item(
            id=uuid.uuid4().hex[:8], kind=spec.kind, topic_id=spec.topic_id, fade_level=spec.fade_level,
            content_md=content_md, note_path=self.note_path_for_today(), created_at=now.isoformat(),
            hints=hints, **(tags or {}),
        )
        self.repo.save_item(item, AnswerKey(item.id, reference_solution, rubric, check, **(key_extra or {})))
        text = read_note(self.config.vault, item.note_path) or note_header(now.strftime("%Y-%m-%d"))
        write_note(self.config.vault, item.note_path, text + item_section(item, spec.topic_title, now.strftime("%H:%M")))
        s.phase, s.pending_spec, s.item_id, s.hints_given = Phase.AWAITING_ANSWER, None, item.id, 0
        self.save_session(s)
        return item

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
    return {"stage": r.stage.value, "mode": r.mode.value, "mastery": round(r.mastery, 2),
            "fade_level": r.fade_level, "tier": r.tier}
