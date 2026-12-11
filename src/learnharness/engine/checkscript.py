"""Decide how an item's final answer is checked, asking a model for a script when needed.

symbolic / numeric with a sympy-parsable answer  -> the existing checkers.
script, or an answer not writable in sympy       -> checker_writer writes `check(answer)`;
  the sandbox (cf. checking/sandbox.py) must accept the reference answer and reject
  every wrong answer. One retry with the failure shown; then check type "none".
Every decision is appended to the log that is stored with the answer key.
"""

from __future__ import annotations

from learnharness.checking.sandbox import verify_script
from learnharness.engine.validate import sympy_answer_ok
from learnharness.grading.runners import Runner, RunnerError
from learnharness.model.activities import CheckSpec
from learnharness.pedagogy.briefs import render_check_script_prompt


def _code(reply: str) -> str:
    if "```" in reply:
        body = reply.split("```", 2)[1]
        return body.split("\n", 1)[1] if body.lower().startswith("python") else body
    return reply


def _script_for(checker: Runner, reference: str, description: str, wrong: list[str], log: list[str]) -> str | None:
    failure = None
    for attempt in (1, 2):
        try:
            script = _code(checker.run(render_check_script_prompt(reference, description, wrong, failure))).strip()
        except RunnerError as exc:
            failure = f"the checker writer failed: {exc}"
        else:
            failure = verify_script(script, reference, wrong) if "def check" in script else "no `def check(answer)` in the reply"
            if failure is None:
                log.append(f"check script accepted (attempt {attempt})")
                return script
        log.append(f"check script rejected (attempt {attempt}): {failure}")
    return None


def build_check(
    checker: Runner | None, check_type: str, final_answer: str | None, tolerance: float | None,
    description: str, wrong_answers: list[str], log: list[str],
) -> CheckSpec:
    final_answer = (final_answer or "").strip() or None
    if check_type == "none" or not final_answer:
        if check_type != "none":
            log.append(f"check_type {check_type!r} but no final_answer: no code check")
        return CheckSpec()
    if check_type in ("symbolic", "numeric") and sympy_answer_ok(final_answer):
        return CheckSpec(check_type, final_answer, tolerance if check_type == "numeric" else None)
    if check_type in ("symbolic", "numeric"):
        log.append(f"final answer {final_answer!r} is not valid sympy syntax; trying a check script")
    if checker is None or not wrong_answers:
        log.append("no checker writer or no wrong answers to test with: no code check")
        return CheckSpec()
    script = _script_for(checker, final_answer, description, wrong_answers, log)
    if script is None:
        log.append("fell back to check type 'none' (the grader model sees the answer alone)")
        return CheckSpec()
    return CheckSpec("script", final_answer, script=script)
