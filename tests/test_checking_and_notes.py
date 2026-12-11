import pytest

from learnharness.checking.dispatch import run_check
from learnharness.model.activities import ActivityKind, CheckSpec, Item
from learnharness.notes.parse import extract_answer, extract_final_answer
from learnharness.notes.render import insert_after_answer, item_section


@pytest.mark.parametrize("expected,given", [
    ("1/6", "2/12"), ("1/6", "$\\frac{1}{6}$"), ("(x+1)^2", "x^2 + 2x + 1"),
    ("sqrt(2)/2", "1/sqrt(2)"), ("n*(n-1)/2", "(n^2 - n)/2"), ("0.25", "1/4."),
])
def test_symbolic_equivalent(expected, given):
    r = run_check(CheckSpec("symbolic", expected), given)
    assert r.checked and r.correct


def test_symbolic_wrong_and_unparsable():
    assert run_check(CheckSpec("symbolic", "1/6"), "1/5").correct is False
    assert run_check(CheckSpec("symbolic", "1/6"), "one sixth?").checked is False


def test_numeric_tolerance_and_missing_answer():
    assert run_check(CheckSpec("numeric", "1/3", 1e-2), "0.333").correct
    assert run_check(CheckSpec("numeric", "1/3", 1e-4), "0.33").correct is False
    assert run_check(CheckSpec("numeric", "1/3"), None).checked is False
    assert run_check(CheckSpec("none"), "anything").checked is False


def test_note_roundtrip():
    item = Item("abc", ActivityKind.PRACTICE, "t", 1, "Question?", "sessions/x.md", "now")
    note = "# Session\n" + item_section(item, "Topic", "09:00")
    assert extract_answer(note, "abc") == ""
    note = note.replace("<!-- answer:abc -->\n", "<!-- answer:abc -->\nwork\nFinal answer: 1/6\n")
    ans = extract_answer(note, "abc")
    assert extract_final_answer(ans) == "1/6"
    note = insert_after_answer(note, "abc", "> [!note] fb\n")
    assert note.index("fb") > note.index("<!-- /answer:abc -->")
    assert extract_answer(note, "missing") is None


def test_final_answer_takes_last_line_and_tolerates_bold():
    assert extract_final_answer("Final answer: 2\n**Final answer:** 3") == "3"
    assert extract_final_answer("no final line") is None
