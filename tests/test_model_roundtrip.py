"""New model fields round-trip, and old state files (without them) still load."""

from learnharness.model.activities import ActivityKind, AnswerKey, CheckSpec, Item
from learnharness.model.sources import BankEntry, Source
from learnharness.store.courses import parse_course


def test_item_and_key_roundtrip_with_new_fields():
    item = Item(id="a", kind=ActivityKind.PRACTICE, topic_id="t", fade_level=1, content_md="q", note_path="n.md",
                created_at="x", question_type="qt", solo_level=3, transfer="near")
    assert Item.from_dict(item.to_dict()) == item
    src = Source("https://e.org/ms.pdf", "Paper 1", "mark_scheme", "M1 for 1/6")
    key = AnswerKey("a", "ref", "rubric", CheckSpec("script", "1/6", script="def check(a): return True"),
                    rubric_tier=1, sources=[src], generation_log=["x"])
    assert AnswerKey.from_dict(key.to_dict()) == key


def test_old_state_files_still_load():
    old_item = {"id": "a", "kind": "practice", "topic_id": "t", "fade_level": 0, "content_md": "q",
                "note_path": "n.md", "created_at": "x", "hints": []}
    item = Item.from_dict(old_item)
    assert (item.question_type, item.solo_level, item.transfer) == ("", 0, "none")
    key = AnswerKey.from_dict({"item_id": "a", "reference_solution": "r", "rubric": "",
                               "check": {"type": "symbolic", "answer": "1", "tolerance": None}})
    assert key.rubric_tier == 3 and key.sources == [] and key.check.script is None


def test_bank_entry_roundtrip():
    e = BankEntry("b1", "t", "Q?", "A.", 1, [Source("https://e.org", "T", "mark_scheme", "A.")])
    assert BankEntry.from_dict(e.to_dict()) == e


def test_course_question_types_optional():
    c = parse_course("id: c\ntitle: C\ntopics:\n  - {id: a, title: A, kind: fact}\n"
                     "  - id: b\n    title: B\n    kind: concept\n    question_types:\n"
                     "      - {id: t1, description: 'from a table'}\n      - {id: t2}\n")
    assert c.topics["a"].question_types == ()
    assert [q.id for q in c.topics["b"].question_types] == ["t1", "t2"]
