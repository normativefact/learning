## What to hand back (one JSON object)

Reply with one JSON object and nothing else. It is read by a program, not by a person. A different model grades the learner's answer later, using your `reference_solution` and `rubric`. The learner sees only `content_md`.

Fields:

- `content_md`: exactly what the learner sees. Markdown, maths in `$...$` or `$$...$$`. It must not contain the answer to any question it asks, the reference solution, or hints. If there is a final answer, tell the learner to end with a line `Final answer: ...`.
- `reference_solution`: a complete worked solution to everything the learner is asked.
- `rubric`: 3 to 6 bullet points a grader can apply: the key steps, what earns full and partial credit, and the common errors to look for. Say that any valid alternative method earns full credit. (A published mark scheme is used as given: copy its marking points.)
- `rubric_tier`: 1 if the rubric is a published mark scheme from the question bank below, 2 if it is grounded in a worked solution from the bank, 3 if you wrote it yourself.
- `bank_id`: the `id` of the bank entry you used, or `null`.
- `sources`: a list of `{{"url", "title", "kind", "excerpt"}}` for what you used (copy them from the bank entry); `[]` if none.
- `final_answer`: the single final answer if there is one that code can compare, otherwise `null`. Use sympy syntax when possible (`1/6`, `sqrt(2)/2`, `n*(n-1)/2`). If the answer cannot be written that way (a set, an interval, a sentence, an ordered list), write it as plainly as you can.
- `check_type`: `"symbolic"` (an expression, compared by algebra), `"numeric"` (a decimal), `"script"` (anything else with one right final answer: the engine will have a checker program written from `check_description`), or `"none"` (no single final answer, such as an explanation).
- `check_description`: for `"script"`: what counts as the same answer (equivalent forms, order, units, rounding). Otherwise `""`.
- `wrong_answers`: 2 to 4 plausible wrong final answers a learner might give (common mistakes), written in the form a learner would type. Used to test the checker. `[]` when `check_type` is `"none"`.
- `hints`: 1 to 3 hints, least revealing first. None of them may state the answer.
- `question_type`: the `id` of the question type this item tests, from the list below, or `""` if none fits.
- `solo_level`: 1 if it needs one fact or step, 2 if several separate steps or facts, 3 if the parts must be related to each other, 4 if the learner must generalise or apply it to a new situation.
- `transfer`: `"none"` if it matches what the learner has seen, `"near"` if the same structure in a changed setting, `"far"` if a different-looking setting for the same structure.

Question types for this topic:
{question_types}

## Question bank for this topic

These are real questions with their published answers, found on the web. If an entry fits this activity (right level, right kind of question), use its question and its mark scheme or solution as given, and set `rubric_tier` to its `tier` (1 or 2) and `bank_id` to its `id`. You may adapt wording for the format of this activity, but keep the mathematics and the marking points. If no entry fits, write a new question yourself: set `rubric_tier` to 3, `bank_id` to `null` and `sources` to `[]`.

{bank}
