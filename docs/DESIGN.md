# Design notes

Why the engine teaches the way it does. Code locations are in `CODEMAP.md`.

## Principles

- **The engine decides; the CLI agent writes.** Teaching decisions are code
  (`pedagogy/`), so they are identical in Claude Code, Codex and Antigravity,
  and they survive the agent's context being compressed. The agent fills briefs.
- **No API spend.** The session agent and the grader both run on the learner's
  CLI subscriptions. Graders are one-shot subprocess calls (`claude -p`,
  `codex exec`, `agy -p`).
- **Answers are written in Obsidian, not the terminal.** Notes render LaTeX and
  give room for long answers.

## Beginner and expert modes, per topic

Expertise is tracked separately for each topic, because the expertise reversal
effect applies to each topic on its own. A new topic starts with a one-question
diagnostic (a first-step check). A strong answer puts that topic in expert mode:
open problems only. A weak open problem drops it back to the beginner path.

## Beginner paths (small-d direct instruction)

| Knowledge type | Sequence |
| --- | --- |
| Fact | Pretest guess → explicit statement + immediate recall |
| Concept | Productive failure with contrasting cases → consolidation built on the learner's attempts → worked example → faded practice → analysis |
| Procedure | Worked example with self-explanation prompts → faded practice → full problems → analysis |

Evidence behind the choices:
- Productive failure helps conceptual understanding and transfer, not
  procedures, and only with contrasting cases or instruction built on the
  learner's attempts (Loibl, Roll & Rummel, 2017). So it is used for concepts,
  and consolidation always receives the learner's attempt.
- For complex material, explicit instruction before problem solving wins
  (Ashman, Kalyuga & Sweller, 2020). Analysis questions therefore come last.
- Pretest questions help only for the item asked ("Guessing as a learning
  intervention", Psychonomic Bulletin & Review, 2024, meta-analysis),
  so pretests target the exact facts about to be taught.
- Adaptive fading beats fixed fading (Salden et al., 2010): the fade level moves
  with each score (`pedagogy/fading.py`).

## Grading

- Final answers are checked by code (sympy) where possible.
- A separate model grades reasoning against a rubric written when the item was
  created. It sees nothing of the tutoring conversation and runs from a neutral
  directory so it does not load the vault's tutor instructions.
- A wrong final answer caps the model's score at 0.6.
- Disputes are logged as calibration data (`engine/assist.py`); they do not
  change the grade or the learner record. A second opinion from another grader
  is planned but not built.

## Content pipeline (one-shot generation)

- **Discovery** (`learn discover`) makes one web-searching call that returns a course and
  a bank of real questions with their mark schemes. Verification is code: every source URL
  is fetched and its excerpt must appear in the page (`discovery/verify.py`). Prompts ask;
  code checks. The bank lives outside the vault because it holds mark schemes.
- **Rubric tiers.** 1 = a published mark scheme, 2 = grounded in a found worked solution,
  3 = written by the model. The engine, not the writer, assigns tier 1 or 2, and only
  to an item that actually used a verified bank entry.
- **Generation.** In `oneshot` mode `tutor_next` has a writer model produce the item as
  JSON, so the session agent receives only a note path and never sees an answer key. The
  writer should be a different family from the graders (same-family is warned about on
  load). `session` mode (v0) remains as the default fallback when the writer fails twice.
- **Checks.** Symbolic or numeric where the answer is a sympy expression. Otherwise a
  second, cheaper model writes `check(answer)`; it is accepted only if it passes the
  reference answer and fails every plausible wrong answer, and it runs in a sandbox
  (`checking/sandbox.py`). If no script survives, the item has no code check and the
  grader model grades alone.
- **Item tags** (`question_type`, `solo_level`, `transfer`) are stored for a later
  scheduler; nothing reads them yet.

## Information hiding

Answer keys and progress live outside the vault (`store/paths.py`). The engine,
not the agent, writes notes. In `session` mode (v0) the session agent writes the
reference solution itself, so it does see it; it is told not to reveal it, and the
engine rejects items whose content contains the reference. In `oneshot` mode the
agent never sees it: `tutor_next` returns a note path only.
