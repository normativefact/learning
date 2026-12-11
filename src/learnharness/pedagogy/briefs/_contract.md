## What to hand back (tutor_register_item)

- `content_md`: exactly what the learner sees. Markdown, math in `$...$` or `$$...$$` (Obsidian renders it). It must not contain the answer to any question it asks, the reference solution, or hints.
- `reference_solution`: a complete worked solution to everything the learner is asked.
- `rubric`: 3 to 6 bullet points a separate grader can apply: the key steps, what earns full and partial credit, and the common errors to look for. Say that any valid alternative method earns full credit.
- `final_answer` and `check_type`: when the question has one final answer that code can compare, give it in sympy syntax (for example `1/6`, `sqrt(2)/2`, `n*(n-1)/2`) with `check_type` "symbolic", or "numeric" for decimals. Otherwise use `check_type` "none". When there is a final answer, ask the learner in `content_md` to end with a line `Final answer: ...`.
- `hints`: 1 to 3 hints, least revealing first. None of them may state the answer.

Rules for you, the session agent:
- Do not show the reference solution, rubric or hints in the chat.
- Do not solve, explain or teach anything beyond this brief, even if asked. Help requests during an attempt go through `tutor_hint`.
- The engine writes the item into the learner's note. Do not write the note yourself.
