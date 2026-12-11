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

## Information hiding

Answer keys and progress live outside the vault (`store/paths.py`). The engine,
not the agent, writes notes. In v0 the session agent writes the reference
solution itself, so it does see it; it is told not to reveal it, and the engine
rejects items whose content contains the reference.
