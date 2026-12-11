## Write a Python answer checker

A learner will type the final answer to a question. Write a Python function that decides whether it is correct.

Reference final answer: {reference}
What counts as the same answer: {description}

Plausible wrong answers that must be rejected:
{wrong_answers}

Requirements:

- Define `check(answer: str) -> bool`. It receives the learner's text after `Final answer:`, as typed.
- Be tolerant of formatting (spaces, case, `^` for powers, `1/6` versus `0.1667` only if the description allows it) and strict about the value.
- Use only the standard library and `sympy` if needed. No network, no files, no input.
- Return `False` (do not raise) for text it cannot parse.
- It must return `True` for the reference answer and `False` for every wrong answer above.

Reply with the code in one ```python block and nothing else.
{failure}
