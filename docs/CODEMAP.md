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
| Change what the one-shot item writer is told | `pedagogy/briefs/_contract_oneshot.md` (format), `pedagogy/briefs/<kind>.md` (method) |
| How does `tutor_next` write an item itself? | `engine/oneshot.py` → `engine/generate.py` → `engine/checkscript.py` |
| How is a course found on the web? | `engine/discover.py`, `discovery/discovery_prompt.md`, `discovery/verify.py` |
| Check that each runner CLI works | `grading/smoke.py` (`learn smoke`) |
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
- `topics.py`: Topic (with QuestionType), KnowledgeType (fact/concept/procedure), Course with prerequisite validation
- `sources.py`: Source (URL + verbatim excerpt), BankEntry (a found question with its mark scheme), rubric tiers
- `learner.py`: TopicRecord (stage, mode, mastery, fade level, kb tier), LearnerModel, Stage, Mode
- `activities.py`: ActivityKind, ActivitySpec, Item (with scheduler tags and probe id), AnswerKey (rubric tier, sources, probe id), CheckSpec (incl. `script`), UNGRADED_KINDS
- `grades.py`: MechanicalResult, Grade, Attempt

**pedagogy/**: pure decisions
- `thresholds.py`: every tunable number
- `progression.py`: stage transitions after an activity; beginner paths per knowledge type; expert mode and demotion
- `policy.py`: record → next (ActivityKind, fade level)
- `sequencing.py`: next topic (prerequisites, continue in-progress topics first)
- `fading.py`: adaptive fade level
- `tiers.py`: pilot tier-advance rule after a bridge-targeted passing grade
- `briefs.py` + `briefs/*.md`: the instructions sent to the content writer, one template per activity kind; `_contract_oneshot.md` (JSON reply, question bank) and `_check_script.md` (checker writer); tier view appended for kb courses

**checking/**: code-based answer checks
- `dispatch.py`: entry point, picks the checker from a CheckSpec
- `symbolic.py`: sympy equivalence
- `numeric.py`: relative tolerance
- `parsing.py`: tolerant parsing of learner input (`^`, implicit multiplication, simple LaTeX)
- `sandbox.py`: runs a model-written `check(answer)` script (`python -I`, temp dir, timeout, no network via `unshare`); lists what it does not cover

**notes/**: Obsidian markdown, pure strings
- `markers.py`: HTML-comment delimiters for items and answer areas
- `render.py`: item sections, grade, reveal and hint callouts, insertion after an answer
- `parse.py`: answer text and `Final answer:` extraction

**grading/**: a separate model grades the reasoning
- `grader.py`: runs graders in order, reconciles with the code check, falls back
- `runners.py`: subprocess runners for `claude -p`, `codex exec`, `agy -p`, `gemini -p`, `claude-haiku`; search-enabled commands; opt-in `pty`
- `ptyrun.py`: run a command under a pseudo-terminal (for CLIs that print nothing to a pipe)
- `mock.py`: MockRunner, the offline model (grader, item writer and checker writer replies)
- `smoke.py`: the three `learn smoke` checks (grading, empty output, web search) and the result table
- `prompt.py` + `grader_prompt.md`: the grader prompt
- `schema.py`: parse and validate the grader's JSON

**discovery/**: finding a course and questions on the web (imports model and grading)
- `prompt.py` + `discovery_prompt.md`: the discovery and repair prompts
- `parse.py`: the reply into a course dict, topic sources and bank entries
- `fetch.py`: HTTP fetch with a 15 s timeout; HTML and PDF (pypdf) to text; the injectable Fetcher
- `verify.py`: keep a source only if its URL opens and its excerpt is in the page

**store/**: disk
- `config.py`: the vault's `learn.toml`
- `paths.py`: state directory outside the vault
- `repo.py`: StateRepo for learner, session, items, keys, attempts, disputes, source bank (and which entries are used)
- `courses.py`: course loading (vault `knowledge/`, then vault `courses/`, then packaged)
- `kb.py`: the only harness module importing `kb`; map lookup, Course projection, writer/check/tier views
- `jsonio.py`: atomic JSON and JSONL
- `notes_io.py`: note file I/O

**engine/**: orchestration
- `service.py`: TutorService (status, next, register_item, `store_item`; delegates the rest)
- `oneshot.py`: `tutor_next` in one-shot mode: generate, store, return only the note path
- `generate.py`: writer call, JSON parse and validation, one retry, question-bank use
- `checkscript.py`: symbolic/numeric check or a verified model-written script, with fallback to none
- `validate.py`: item checks shared by session and one-shot mode
- `discover.py`: `learn discover`: run, verify, write `courses/<id>.yaml` and the bank
- `smokegen.py`: `learn smoke --generate`: one timed item in a throwaway vault
- `submit.py`: the submit flow
- `assist.py`: hint, skip, dispute, consolidation context
- `session.py`: phase machine (idle → awaiting_item → awaiting_answer)
- `factory.py`: build a service for a vault
- `errors.py`: TutorError, PhaseError

**mcp_server/**: thin wrapper
- `server.py`: the seven `tutor_*` tools; converts engine errors to ToolError so their text reaches the agent
- `instructions.py`: server-wide instructions sent at connection

**Entry points**
- `cli.py`: `learn init-vault | serve | status | courses | try-grader | smoke | discover | proto`
- `vaultinit/init.py`, `vaultinit/configs.py`: vault setup and per-CLI MCP configs

**proto/**: manual-prototype kit, `learn proto ...` (entry-point layer; no model calls, never picks topic, activity or fade)
- `cli.py`: the `proto` subcommands, error display
- `workspace.py`: find `proto.toml` (cwd, parents or `--dir`); course and topic lookup
- `init.py`, `syllabus.py`: `proto init`, `syllabus.md` (topic table, question bank per topic)
- `writer.py` + `templates/writer_manual.md`: the three-turn writer prompt; starts the activity
- `grader.py` + `templates/grader_manual.md`: saves the KEY, builds the grader prompt, records answer time
- `log.py`, `logrow.py`: grade into the note; sheet row in chunks (`COLUMNS`, `COMPUTED`)
- `keyparse.py`, `labelled.py`: parse the KEY reply and the grader reply (`Label: value` fields)
- `session_note.py`, `state.py`: the day's note section (by activity id); `.proto/current.json`
- `cards.py`: Anki import file per topic; `clip.py`: clipboard (optional `pyperclip`) or BEGIN/END print
- `activities.py`, `clock.py`, `errors.py`: activity names and labels, time, ProtoError

## kb/ (separate package: the knowledge database)

Not part of the harness: `kb` never imports `learnharness`. See `docs/KNOWLEDGE_DB.md`.
- `model.py`: KnowledgeMap, Concept, Tier, Bridge, Property, Notation, Source, QuestionType, Probe, Verifier, Claim (pure data)
- `load.py`: YAML map to model
- `load_v0.py`: tolerant parsing of schema v0 sources, question types, probes/verifiers, claims
- `schema.py`: schema_version, kebab ids, kind enum, sources registry, notation type/agreement, question_types
- `probes.py`: probe references, verifier shape per kind, sympy parse, case-pinned agreement
- `provenance.py`: claim path/source/alignment/quote/interval checks and `gamma(concept)`
- `report.py`: warnings and report text (per-concept gamma, map counts)
- `view.py`: tier-aware read views (`ConceptView`, `TierView`, `BridgeView`, `ProbeView`, `writer_view`, `check_view`)
- `semantics.py`: `descending`, `failing_block` on the finite case model
- `validate.py`: orchestrates graph, schema, partition, refinement, descent, witness, probe and provenance checks
- `project.py`: map to the learnharness course YAML (the seam; includes question_types and resolved source citations)
- `cli.py`: `kb validate [--strict] [--report] | report | project`
- `samples/conditional-probability.yaml`: prototype two-concept slice (legacy-valid)
- `samples/conditional-probability-v0.yaml`: schema v0 feature showcase (strict-clean)

## Not built yet

- A scheduler that uses the item tags (`question_type`, `solo_level`, `transfer`), prefetching items, and a second-opinion grader for disputes.
- Anki sync (AnkiConnect) and review scheduling of mastered topics.
- PRM800K grader benchmark.
- Disputes changing the learner record (they are only logged now).
