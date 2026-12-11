"""proto: KEY and grader parsing, log chunks, Anki file. All offline."""

import pytest

from learnharness.proto import logrow
from learnharness.proto.errors import ProtoError
from learnharness.proto.keyparse import parse_grade, parse_key

FULL = """- Reference solution: 3 choices then 2.
Final answer: 6 (inside the solution)
So 6.
- Rubric:
  - picks the multiplication principle
  - gets 6
- Final answer: 6
- Rubric tier: 2 - https://example.org/sol
- Question type: `count-orderings`
- SOLO level: 2
- Transfer: near
"""


def test_key_complete():
    key, missing = parse_key(FULL)
    assert missing == []
    assert key.reference_solution.endswith("So 6.") and "inside the solution" in key.reference_solution
    assert key.rubric == "- picks the multiplication principle\n- gets 6" or key.rubric.splitlines()[1] == "- gets 6"
    assert (key.final_answer, key.tier, key.question_type, key.solo, key.transfer) == ("6", "2", "count-orderings", "2", "near")
    assert "example.org" in key.tier_note


def test_key_partial_reports_missing():
    key, missing = parse_key("Reference solution: x\nRubric: y\nFinal answer: none")
    assert missing == ["Rubric tier", "Question type", "SOLO level", "Transfer"]
    assert key.final_answer == "none" and key.tier == ""


def test_key_odd_formatting():
    text = "## Reference solution\nWork.\n**RUBRIC:** a\n**Final Answer**: 1/6\n**Rubric tier:** 1\n* question type: none\n> Solo Level: 4\ntransfer: FAR"
    key, missing = parse_key(text)
    assert missing == []
    assert (key.reference_solution, key.rubric, key.final_answer) == ("Work.", "a", "1/6")
    assert (key.tier, key.question_type, key.solo, key.transfer) == ("1", "none", "4", "far")


def test_grade_complete():
    g, missing = parse_grade("Score: 0.5\nVerdict: partial\nFirst error: step 2\nMisconceptions: none\nFeedback: Close.\nSecond line.")
    assert missing == [] and g.score == 0.5 and g.verdict == "partial" and g.feedback == "Close.\nSecond line."


@pytest.mark.parametrize("reply", ["Verdict: correct\nFeedback: ok", "Score: 1.5\nVerdict: correct", "Score: high"])
def test_grade_bad_score_stops_and_shows_reply(reply):
    with pytest.raises(ProtoError) as exc:
        parse_grade(reply)
    assert reply in str(exc.value)


def test_log_chunks_skip_effective_score():
    values = {c: c[:3] for c in logrow.COLUMNS}
    values["Effective score"] = "SECRET"
    (a, first), (h, second) = logrow.chunks(values)
    assert (a, h) == ("A", "H")
    assert first.split("\t") == ["Dat", "Top", "Act", "Fad", "Sco", "Hin"]
    assert second.split("\t")[0] == "Min" and len(second.split("\t")) == 8
    assert "SECRET" not in first + second


def test_log_chunks_single_when_computed_moves_to_end(monkeypatch):
    cols = [c for c in logrow.COLUMNS if c != "Effective score"] + ["Effective score"]
    monkeypatch.setattr(logrow, "COLUMNS", cols)
    assert [(letter, len(t.split("\t"))) for letter, t in logrow.chunks({})] == [("A", 14)]


def test_log_chunks_clean_tabs_and_newlines():
    (_, first), (_, second) = logrow.chunks({"Friction": "a\tb\nc", "Score": 0})
    assert second.endswith("a b c") and first.split("\t")[4] == "0"
