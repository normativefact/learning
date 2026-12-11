"""One-shot generation in tutor_next, with canned writer output. No model is called."""

import json

import pytest
from conftest import FakeClock, set_generation, write_answer

from learnharness.engine.errors import PhaseError
from learnharness.engine.factory import build_service
from learnharness.grading.mock import CANNED_ITEM, MockRunner
from learnharness.model.sources import BankEntry, Source
from learnharness.store.config import load_config

REF = "exactly one of them is a 3"


class Scripted:
    """A runner that replays replies in order and records prompts."""

    def __init__(self, *replies, name="scripted"):
        self.name, self.replies, self.prompts = name, list(replies), []

    def run(self, prompt):
        self.prompts.append(prompt)
        return self.replies.pop(0)


def item(**over) -> str:
    return json.dumps({**CANNED_ITEM, **over})


def make(vault, writer, checker=None):
    set_generation(vault, "oneshot")
    svc = build_service(vault, runners=[MockRunner()], writer=writer, checker=checker or MockRunner())
    svc.clock = FakeClock()
    return svc


def test_next_returns_only_a_note_path_and_the_item_is_stored(vault):
    svc = make(vault, MockRunner())
    out = svc.next()
    assert set(out) == {"note", "next_step"}
    blob = json.dumps(out)
    assert REF not in blob and "rubric" not in blob.lower() and "1/6" not in blob and "hint" not in blob.lower()
    s = svc.load_session()
    assert s.phase.value == "awaiting_answer"
    it, key = svc.repo.load_item(s.item_id), svc.repo.load_key(s.item_id)
    assert key.check.type == "symbolic" and key.check.answer == "1/6" and key.rubric_tier == 3
    assert it.hints and (it.solo_level, it.transfer) == (1, "none")
    note = (vault / out["note"]).read_text()
    assert "fair six-sided die" in note and REF not in note  # the learner's note holds the question only
    write_answer(svc, "1/6\nFinal answer: 1/6")
    assert svc.submit()["status"] == "graded"  # the full loop works with no register_item call


def test_register_item_is_not_available_in_oneshot_mode(vault):
    svc = make(vault, MockRunner())
    svc.next()
    with pytest.raises(PhaseError, match="Cannot register an item"):
        svc.register_item("x", "y", "z")


def test_invalid_json_gets_one_retry_with_the_error_shown(vault):
    writer = Scripted("Sure! here you go", item(), name="w")
    svc = make(vault, writer)
    assert "note" in svc.next()
    assert len(writer.prompts) == 2 and "was rejected" in writer.prompts[1] and "no JSON object" in writer.prompts[1]
    assert "after one retry" in svc.repo.load_key(svc.load_session().item_id).generation_log[0]


def test_content_that_leaks_the_reference_is_rejected_like_v0(vault):
    leaky = item(content_md="Work it out. " + CANNED_ITEM["reference_solution"] + " " * 3)
    writer = Scripted(leaky, item(), name="w")
    svc = make(vault, writer)
    svc.next()
    assert "contains the reference solution" in writer.prompts[1]


def test_two_failures_fall_back_to_session_mode_for_this_activity(vault):
    writer = Scripted("nope", "still nope", name="w")
    svc = make(vault, writer)
    out = svc.next()
    assert out["fallback"] == "session" and "tutor_register_item" in out["next_step"] and out["brief"]
    assert svc.load_session().phase.value == "awaiting_item"
    reg = svc.register_item("Q?", "A.", "- r")  # v0 path still works
    assert "note" in reg


def test_bank_entry_is_offered_used_and_not_offered_again(vault):
    svc = make(vault, Scripted(item(bank_id="outcomes-events-1", rubric_tier=3), item(), item(), name="w"))
    entry = BankEntry("outcomes-events-1", "outcomes-events", "BANKQ: a coin is tossed twice.", "BANKMS: HH HT TH TT", 1,
                      [Source("https://e.org/p.pdf", "Paper", "mark_scheme", "BANKMS: HH HT TH TT shown")])
    svc.repo.save_bank(svc.course.id, [entry])
    svc.next()
    prompt = svc.writer.prompts[0]
    assert "BANKQ: a coin is tossed twice." in prompt and "BANKMS: HH HT TH TT" in prompt and "id: outcomes-events-1" in prompt
    key = svc.repo.load_key(svc.load_session().item_id)
    assert key.rubric_tier == 1 and key.sources == entry.sources  # taken from the bank, not from the writer's claim
    assert svc.repo.unused_bank(svc.course.id, "outcomes-events") == []
    write_answer(svc, "x"); svc.submit()
    svc.next()
    assert "BANKQ" not in svc.writer.prompts[1]


def test_writer_cannot_claim_a_published_scheme_without_a_bank_entry(vault):
    svc = make(vault, Scripted(item(rubric_tier=1, bank_id="made-up", sources=[{"url": "https://x.org", "kind": "mark_scheme"}]), name="w"))
    svc.next()
    key = svc.repo.load_key(svc.load_session().item_id)
    assert key.rubric_tier == 3
    assert any("was not offered" in line for line in key.generation_log)


def test_script_check_is_built_and_verified(vault):
    reply = item(check_type="script", final_answer="1/6", check_description="1/6 or 0.1667", wrong_answers=["1/3", "0.5"])
    svc = make(vault, Scripted(reply, name="w"), MockRunner())
    svc.next()
    key = svc.repo.load_key(svc.load_session().item_id)
    assert key.check.type == "script" and "def check" in key.check.script
    write_answer(svc, "Final answer: 0.1667")
    assert svc.submit()["graded_by"] == "mock"
    attempt = svc.repo.attempts()[0]
    assert attempt.grade.mechanical["correct"] is True and attempt.grade.mechanical["detail"] == "checked by script"


def test_unparseable_symbolic_answer_goes_to_a_script(vault):
    reply = item(check_type="symbolic", final_answer="1/6 or 0.1667 (either form)", wrong_answers=["1/3", "0.5"])
    ok = "```python\ndef check(a):\n    return a.strip().startswith('1/6')\n```"
    svc = make(vault, Scripted(reply, name="w"), Scripted(ok, name="c"))
    svc.next()
    key = svc.repo.load_key(svc.load_session().item_id)
    assert key.check.type == "script" and any("not valid sympy syntax" in x for x in key.generation_log)


def test_bad_scripts_are_retried_once_then_check_type_none(vault):
    bad = "```python\ndef check(a):\n    return True\n```"  # accepts the wrong answers
    checker = Scripted(bad, bad, name="c")
    reply = item(check_type="script", final_answer="1/6", wrong_answers=["1/3", "1/2"])
    svc = make(vault, Scripted(reply, name="w"), checker)
    svc.next()
    key = svc.repo.load_key(svc.load_session().item_id)
    assert key.check.type == "none"
    assert len(checker.prompts) == 2 and "previous attempt was rejected" in checker.prompts[1]
    assert any("fell back to check type 'none'" in x for x in key.generation_log)
    assert svc.load_session().phase.value == "awaiting_answer"  # the item is still issued


def test_second_script_attempt_can_succeed(vault):
    bad = "```python\ndef check(a):\n    return False\n```"
    good = "```python\ndef check(a):\n    return a.strip() == '1/6'\n```"
    reply = item(check_type="script", final_answer="1/6", wrong_answers=["1/3", "1/2"])
    svc = make(vault, Scripted(reply, name="w"), Scripted(bad, good, name="c"))
    svc.next()
    key = svc.repo.load_key(svc.load_session().item_id)
    assert key.check.type == "script" and "accepted (attempt 2)" in key.generation_log[-1]


def test_script_check_needs_wrong_answers(vault):
    reply = item(check_type="script", final_answer="1/6", wrong_answers=[])
    writer = Scripted(reply, item(), name="w")
    make(vault, writer).next()
    assert "wrong_answers must have 2 to 4 entries" in writer.prompts[1]


def test_question_type_is_checked_against_the_topic(vault):
    svc = make(vault, Scripted(item(question_type="made-up", solo_level=9, transfer="sideways"), name="w"))
    svc.next()
    it = svc.repo.load_item(svc.load_session().item_id)
    assert (it.question_type, it.solo_level, it.transfer) == ("", 0, "none")


def test_same_family_writer_and_grader_warns_on_load(tmp_path):
    (tmp_path / "learn.toml").write_text('graders = ["claude-haiku"]\n[generation]\nwriter = "claude"\n')
    assert "same model family" in load_config(tmp_path).warnings[0]
    (tmp_path / "learn.toml").write_text('graders = ["codex"]\n')  # defaults: writer claude
    assert load_config(tmp_path).warnings == []
    (tmp_path / "learn.toml").write_text('graders = ["claude"]\n[generation]\nmode = "session"\n')
    assert load_config(tmp_path).warnings == []  # nothing to warn about when the writer is unused
    (tmp_path / "learn.toml").write_text('[generation]\nmode = "banana"\n')
    with pytest.raises(ValueError, match="mode"):
        load_config(tmp_path)


def test_status_shows_mode_and_warnings(vault):
    svc = make(vault, MockRunner())
    assert svc.status()["generation"] == "oneshot"


def test_smoke_generate_uses_a_throwaway_state(vault):
    from learnharness.engine.smokegen import smoke_generate

    set_generation(vault, "oneshot")
    ok, report = smoke_generate(vault)
    assert ok and "one diagnostic item for 'outcomes-events'" in report and "check: symbolic" in report
    assert list((vault / "sessions").glob("*.md")) == []  # the real vault is untouched
    assert list(load_config(vault).state_dir.joinpath("items").glob("*.json")) == []
