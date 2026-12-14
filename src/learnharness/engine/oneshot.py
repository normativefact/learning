"""One-shot mode for tutor_next: generate the item, store it, tell the agent only where it is.

cf. generate.py (the writer call), service.py (store_item, the shared registration path).
The return value never contains content, solution, rubric or hints.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from learnharness.engine.generate import GenerationError, generate_item
from learnharness.model.activities import ActivitySpec
from learnharness.store.kb import writer_view_for

if TYPE_CHECKING:
    from learnharness.engine.service import TutorService

__all__ = ["GenerationError", "generate_and_register"]


def generate_and_register(svc: "TutorService", spec: ActivitySpec, topic) -> dict:
    """Raise GenerationError if the writer fails twice; the caller then falls back to session mode."""
    bank = svc.repo.unused_bank(svc.course.id, topic.id)
    prereqs = [svc.course.topic(p).title for p in topic.prereqs]
    tier = svc.repo.load_learner(svc.course.id).record(topic.id).tier
    tier_view = writer_view_for(svc.kb_map, topic.id, tier)
    g = generate_item(svc.writer, svc.checker, spec, topic, prereqs, bank, tier_view=tier_view)
    s = svc.load_session()
    item = svc.store_item(
        spec, s, g.content_md, g.reference_solution, g.rubric, g.check, g.hints,
        tags={"question_type": g.question_type, "solo_level": g.solo_level, "transfer": g.transfer,
              "probe_id": g.probe_id},
        key_extra={"rubric_tier": g.rubric_tier, "sources": g.sources, "generation_log": g.log,
                   "probe_id": g.probe_id},
    )
    if g.bank_id:
        svc.repo.mark_bank_used(svc.course.id, g.bank_id)
    return {
        "note": item.note_path,
        "next_step": (
            f"The activity is ready in {item.note_path}. Tell the learner to open it in Obsidian and answer "
            "under 'Your answer'; do not repeat its content. When they say they are done, call tutor_submit."
        ),
    }
