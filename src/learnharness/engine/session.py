"""The session phase machine.

  IDLE ──tutor_next──▶ AWAITING_ITEM ──tutor_register_item──▶ AWAITING_ANSWER
    ▲                                                            │
    └──────────────── tutor_submit (graded) / tutor_skip ────────┘

Each tool checks the phase first, so a coding agent cannot jump ahead (for
example, fetch the next activity before the learner has answered).
cf. service.py and submit.py for the transitions; store/repo.py for persistence.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum

from learnharness.engine.errors import PhaseError


class Phase(str, Enum):
    IDLE = "idle"
    AWAITING_ITEM = "awaiting_item"      # a spec was issued; the agent must write it
    AWAITING_ANSWER = "awaiting_answer"  # an item is in the note; the learner must answer


_HOW_TO_PROCEED = {
    Phase.IDLE: "Call tutor_next to get the next activity.",
    Phase.AWAITING_ITEM: "Write the pending activity and call tutor_register_item (or tutor_skip).",
    Phase.AWAITING_ANSWER: "The learner must answer in the note; then call tutor_submit (or tutor_skip).",
}


@dataclass
class SessionState:
    phase: Phase = Phase.IDLE
    pending_spec: dict | None = None
    item_id: str | None = None
    hints_given: int = 0
    last_graded_item: str | None = None

    def require(self, *allowed: Phase, action: str) -> None:
        if self.phase not in allowed:
            raise PhaseError(
                f"Cannot {action} now: the session is {self.phase.value}. {_HOW_TO_PROCEED[self.phase]}"
            )

    def to_idle(self) -> None:
        self.phase, self.pending_spec, self.item_id, self.hints_given = Phase.IDLE, None, None, 0

    def to_dict(self) -> dict:
        d = asdict(self)
        d["phase"] = self.phase.value
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "SessionState":
        if not d:
            return cls()
        d = dict(d)
        d["phase"] = Phase(d.get("phase", "idle"))
        return cls(**d)
