"""StateRepo: load and save everything the engine remembers.

  learner.json      LearnerModel (cf. model/learner.py)
  session.json      session phase and pending work (cf. engine/session.py)
  items/<id>.json   Item as shown to the learner
  keys/<id>.json    AnswerKey (reference, rubric, check). Never inside the vault.
  attempts.jsonl    one Attempt per submission, append-only
  disputes.jsonl    contested grades, append-only (calibration data)
"""

from __future__ import annotations

from learnharness.model.activities import AnswerKey, Item
from learnharness.model.grades import Attempt
from learnharness.model.learner import LearnerModel
from learnharness.store.jsonio import append_jsonl, read_json, read_jsonl, write_json
from learnharness.store.paths import StatePaths


class StateRepo:
    def __init__(self, paths: StatePaths):
        self.paths = paths
        paths.ensure()

    # learner model
    def load_learner(self, course_id: str) -> LearnerModel:
        data = read_json(self.paths.learner)
        if not data or data.get("course_id") != course_id:
            return LearnerModel(course_id=course_id)
        return LearnerModel.from_dict(data)

    def save_learner(self, learner: LearnerModel) -> None:
        write_json(self.paths.learner, learner.to_dict())

    # session state (a plain dict; engine/session.py owns its shape)
    def load_session(self) -> dict:
        return read_json(self.paths.session, default={}) or {}

    def save_session(self, data: dict) -> None:
        write_json(self.paths.session, data)

    # items and answer keys
    def save_item(self, item: Item, key: AnswerKey) -> None:
        write_json(self.paths.items / f"{item.id}.json", item.to_dict())
        write_json(self.paths.keys / f"{item.id}.json", key.to_dict())

    def load_item(self, item_id: str) -> Item:
        data = read_json(self.paths.items / f"{item_id}.json")
        if data is None:
            raise KeyError(f"no item {item_id}")
        return Item.from_dict(data)

    def load_key(self, item_id: str) -> AnswerKey:
        data = read_json(self.paths.keys / f"{item_id}.json")
        if data is None:
            raise KeyError(f"no answer key for item {item_id}")
        return AnswerKey.from_dict(data)

    # attempts and disputes
    def append_attempt(self, attempt: Attempt) -> None:
        append_jsonl(self.paths.attempts, attempt.to_dict())

    def attempts(self, topic_id: str | None = None, kind: str | None = None) -> list[Attempt]:
        out = [Attempt.from_dict(d) for d in read_jsonl(self.paths.attempts)]
        return [a for a in out if (topic_id is None or a.topic_id == topic_id) and (kind is None or a.kind == kind)]

    def append_dispute(self, record: dict) -> None:
        append_jsonl(self.paths.disputes, record)
