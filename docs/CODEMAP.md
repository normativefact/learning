# Code map

One line per module. Open only what the question needs; each module's docstring
has `cf.` pointers to its neighbours. All paths are under `src/learnharness/`.

## Where to look for what

| Question | Open |
| --- | --- |
| What happens when the agent calls a tool? | `mcp_server/server.py` → `engine/service.py` |
| What happens on submit (check, grade, feedback)? | `engine/submit.py` |
| Why did the learner get this activity? | `pedagogy/sequencing.py` (topic), `pedagogy/policy.py` (activity) |
| How does a topic move between stages? | `pedagogy/progression.py` |
| Change a threshold (mastery, pass mark, fading) | `pedagogy/thresholds.py` |
| Change what the content writer is told | `pedagogy/briefs/<kind>.md`, `pedagogy/briefs/_contract.md` |
| Change what the grader is told | `grading/grader_prompt.md` |
| Add or fix a grader CLI command | `grading/runners.py` (`DEFAULT_COMMANDS`) or the vault's `learn.toml` |
| How are answers checked by code? | `checking/dispatch.py` |
| How do notes look, and how are answers read back? | `notes/render.py`, `notes/parse.py`, `notes/markers.py` |
| Where is state stored? | `store/paths.py`, `store/repo.py` |
| Add a course | `resources/courses/*.yaml` (format in `intro-probability.yaml`) |
| What gets written into a new vault? | `vaultinit/init.py`, `vaultinit/configs.py`, `resources/vault_template/` |
| What does the tutoring agent in the vault read? | `resources/vault_template/AGENTS.md`, `mcp_server/instructions.py` |

## Modules by layer

Lower layers never import higher ones (enforced by `tests/test_layering.py`).

**model/**: pure data
- `topics.py`: Topic, KnowledgeType (fact/concept/procedure), Course with prerequisite validation
- `learner.py`: TopicRecord (stage, mode, mastery, fade level), LearnerModel, Stage, Mode
- `activities.py`: ActivityKind, ActivitySpec, Item, AnswerKey, CheckSpec, UNGRADED_KINDS
- `grades.py`: MechanicalResult, Grade, Attempt

**pedagogy/**: pure decisions
- `thresholds.py`: every tunable number
- `progression.py`: stage transitions after an activity; beginner paths per knowledge type; expert mode and demotion
- `policy.py`: record → next (ActivityKind, fade level)
- `sequencing.py`: next topic (prerequisites, continue in-progress topics first)
- `fading.py`: adaptive fade level
- `briefs.py` + `briefs/*.md`: the instructions sent to the content writer, one template per activity kind

**checking/**: code-based answer checks
- `dispatch.py`: entry point, picks the checker from a CheckSpec
- `symbolic.py`: sympy equivalence
- `numeric.py`: relative tolerance
- `parsing.py`: tolerant parsing of learner input (`^`, implicit multiplication, simple LaTeX)

**notes/**: Obsidian markdown, pure strings
- `markers.py`: HTML-comment delimiters for items and answer areas
- `render.py`: item sections, grade, reveal and hint callouts, insertion after an answer
- `parse.py`: answer text and `Final answer:` extraction

**grading/**: a separate model grades the reasoning
- `grader.py`: runs graders in order, reconciles with the code check, falls back
- `runners.py`: subprocess runners for `claude -p`, `codex exec`, `agy -p`, `gemini -p`, plus MockRunner
- `prompt.py` + `grader_prompt.md`: the grader prompt
- `schema.py`: parse and validate the grader's JSON

**store/**: disk
- `config.py`: the vault's `learn.toml`
- `paths.py`: state directory outside the vault
- `repo.py`: StateRepo for learner, session, items, keys, attempts, disputes
- `courses.py`: course YAML loading (vault `courses/` overrides packaged)
- `jsonio.py`: atomic JSON and JSONL
- `notes_io.py`: note file I/O

**engine/**: orchestration
- `service.py`: TutorService (status, next, register_item; delegates the rest)
- `submit.py`: the submit flow
- `assist.py`: hint, skip, dispute, consolidation context
- `session.py`: phase machine (idle → awaiting_item → awaiting_answer)
- `factory.py`: build a service for a vault
- `errors.py`: TutorError, PhaseError

**mcp_server/**: thin wrapper
- `server.py`: the seven `tutor_*` tools; converts engine errors to ToolError so their text reaches the agent
- `instructions.py`: server-wide instructions sent at connection

**Entry points**
- `cli.py`: `learn init-vault | serve | status | courses | try-grader`
- `vaultinit/init.py`, `vaultinit/configs.py`: vault setup and per-CLI MCP configs

## Not built yet

- Content generation by a one-shot call (so the session agent never sees the reference). Would reuse `grading/runners.py`.
- Anki sync (AnkiConnect) and review scheduling of mastered topics.
- PRM800K grader benchmark.
- Disputes changing the learner record (they are only logged now).
