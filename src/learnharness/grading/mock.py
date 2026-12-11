"""Offline stand-in for a model, for tests and dry runs (runner name "mock").

It recognises three kinds of prompt and answers each with canned output:
  grader prompt         scores from the code-check line
  item writer prompt    cf. pedagogy/briefs/_contract_oneshot.md, replies with one item as JSON
  check script prompt   cf. pedagogy/briefs/_check_script.md, replies with a checker
Set `MockRunner.writer_replies` to script the writer's replies in a test.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

CANNED_ITEM = {
    "content_md": "A fair six-sided die is rolled once. What is the probability that it shows a 3?\n\nEnd with a line `Final answer: ...`.",
    "reference_solution": "There are 6 equally likely outcomes and exactly one of them is a 3, so the probability is 1/6.",
    "rubric": "- Counts 6 equally likely outcomes\n- Identifies 1 favourable outcome\n- Any valid method earns full credit",
    "rubric_tier": 3, "bank_id": None, "sources": [],
    "final_answer": "1/6", "check_type": "symbolic", "check_description": "", "wrong_answers": ["1/3", "1/2"],
    "hints": ["How many outcomes are there in total?"],
    "question_type": "", "solo_level": 1, "transfer": "none",
}

CANNED_SCRIPT = "def check(answer):\n    return answer.strip().replace(' ', '') in ('1/6', '0.1667')\n"


@dataclass
class MockRunner:
    name: str = "mock"
    calls: list[str] = field(default_factory=list)
    writer_replies: list[str] = field(default_factory=list)  # consumed first, one per writer call

    def run(self, prompt: str) -> str:
        self.calls.append(prompt)
        if "## Write a Python answer checker" in prompt:
            return f"```python\n{CANNED_SCRIPT}```"
        if "## What to hand back (one JSON object)" in prompt:
            return self.writer_replies.pop(0) if self.writer_replies else json.dumps(CANNED_ITEM)
        if "Code check result: correct" in prompt:
            score, verdict = 1.0, "correct"
        elif "Code check result: incorrect" in prompt:
            score, verdict = 0.3, "incorrect"
        else:
            score, verdict = 0.7, "partial"
        return (
            '{"score": %s, "verdict": "%s", "first_error": null, '
            '"misconceptions": [], "feedback": "Mock grade (no model was called)."}' % (score, verdict)
        )
