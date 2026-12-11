import pytest

from learnharness.grading.grader import grade_answer
from learnharness.grading.runners import CommandRunner, MockRunner, make_runner
from learnharness.grading.schema import parse_grade
from learnharness.model.grades import MechanicalResult

WRONG = MechanicalResult(True, False, "wrong")
UNCHECKED = MechanicalResult(False, None, "")


class FixedRunner:
    def __init__(self, text, name="fixed"):
        self.text, self.name = text, name

    def run(self, prompt):
        return self.text


def test_parse_grade_from_fenced_json_and_clamps():
    d = parse_grade('Here:\n```json\n{"score": 1.4, "verdict": "great", "feedback": "ok"}\n```')
    assert d["score"] == 1.0 and d["verdict"] == "correct"
    with pytest.raises(ValueError):
        parse_grade("no json here")


def test_wrong_final_answer_caps_llm_score():
    g = grade_answer([FixedRunner('{"score": 1, "verdict": "correct", "feedback": "x"}')],
                     "practice", "q", "r", "rub", "a", WRONG)
    assert g.score == 0.6 and g.verdict == "partial"


def test_falls_back_to_next_runner_then_code_check():
    bad, good = FixedRunner("garbage", "bad"), FixedRunner('{"score": 0.5, "feedback": "f"}', "good")
    assert grade_answer([bad, good], "practice", "q", "r", "rub", "a", UNCHECKED).grader == "good"
    g = grade_answer([bad], "practice", "q", "r", "rub", "a", WRONG)
    assert g.grader == "code-check" and g.score == 0.0
    g = grade_answer([bad], "practice", "q", "r", "rub", "a", UNCHECKED)
    assert g.verdict == "ungraded"


def test_command_runner_missing_binary_is_a_runner_error():
    g = grade_answer([CommandRunner("nope", ["definitely-not-a-binary-xyz", "{prompt}"])],
                     "practice", "q", "r", "rub", "a", UNCHECKED)
    assert g.verdict == "ungraded" and "command not found" in g.feedback


def test_command_runner_uses_stdin_without_placeholder():
    out = CommandRunner("cat", ["cat"]).run("hello")
    assert out == "hello"


def test_make_runner_names():
    assert isinstance(make_runner("mock"), MockRunner)
    assert make_runner("codex").argv[:2] == ["codex", "exec"]
    assert make_runner("agy", {"agy": ["agy-bridge", "{prompt}"]}).argv[0] == "agy-bridge"
    with pytest.raises(ValueError):
        make_runner("unknown")
