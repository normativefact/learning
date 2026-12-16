# Handoff note for LLMs

Last updated: 2026-12-16 07:23

This is the live state of the project. Update this file as the conversation and
the vault state change.

## What is actually being built right now

The current experiment is an **agent-owned study prototype**, not the old
Python tutoring engine.

- The live vault is `LearningVault/` (git-ignored, untracked).
- The study agent's instructions are `LearningVault/AGENTS.md`.
- The OpenCode commands are `.opencode/commands/learn.md` and `grade.md`.
- The subagents are `.opencode/agents/study-scout.md`, `study-planner.md`,
  `study-writer.md`, and `study-grader.md`. All four are pinned to
  `opencode-go/deepseek-v4.1-flash#max` in their frontmatter to minimize bad
  evidence analysis / grading / writing; the main session agent still uses the
  learner's selected model and variant.
- There is no MCP server, no Python engine, and no fixed course state machine
  for this loop. The agent owns goal clarification, coarse planning, teaching,
  grading, and revision; only small checks are tool-like.
- The retired Pilot 0 `src/learnharness/` and `src/kb/` packages, legacy docs,
  and legacy tests have been completely removed from the repo.

## Current goal state

- **Active goal:** meta-ethics (`LearningVault/study/goal.md` and
  `study/source.md`).
  - Source material: local SEP entry copies in `LearningVault/sources/philosophy/`.
  - This is a test of two things: (1) setting the previous goal aside cleanly,
    and (2) assessing output quality on a domain the learner already knows.
  - Do not special-case the workflow prompts for meta-ethics; the point is to
    see what the same workflow produces.
- **Archived previous goal:** machine learning systems / CS249r book
  (`memory-bandwidth vs compute bottlenecks + INT8/INT4 quantized linear layer`)
  is in `LearningVault/study/archive/2026-12-15-ml-systems/`:
  - `goal.md`, `overview.md`, `plan.md`, `map.yaml`, `progress.md`, `source.md`
  - `keys/diag-001.md` (hidden diagnostic key)
  - `sessions/2026-12-15-roofline-quant-diagnostic.md`
  - its source files remain in `LearningVault/sources/cs249r_book/vol1/`.
- Active meta-ethics state (as of 2026-12-16 03:03): overview confirmed; T1
  check `check-t1-001` scored 1.00; T2 check `q-6b2e9f41` scored 1.00; T3
  orientation `orientation-t3-001` + check `q-8f3d2a7c` are in
  `sessions/2026-12-15-metaethics.md` (T3 check awaiting learner answer); T4
  orientation `orientation-t4-001` + check `q-4e8b2a6f` are prefetched and
  ready in `study/queue/`, hidden with key in `study/keys/`. Do not read keys
  as main agent.
- Workflow update now in effect: **chat is the interface; files are memory.**
  `/learn` must present the goal reminder, overview, orientation, check, and
  feedback directly in chat and not require the learner to open a file. Opening a
  territory generates orientation + first check together (no "tell me when
  you're ready" wait). After presenting a step, background prefetch the next
  territory into `study/queue/`; on `/learn`/`/grade`, promote ready queued items
  only when next needed.

## How the prototype works

Run OpenCode from `LearningVault/` and use `/learn` or `/grade`.

### Coarse-first gate (important)

1. `/learn` reads `study/goal.md`, `study/source.md`, and existing
   `overview.md` / `plan.md` / `map.yaml` / `progress.md`.
2. If `study/overview.md` is missing (or goal changed), it spawns `study-scout`
   and `study-planner` to write:
   - `study/overview.md`: 3–5 coarse territories with R0 gist, R1 intuition,
     relations, capstone ladder, out-of-scope, and a "confirm/correct" step.
   - `study/plan.md`: Stage 0 orientation, then staged zooming into one
     territory at a time.
   - `study/map.yaml`: hierarchical map (`zoom: 0` goal, `zoom: 1` territories,
     R0–R4 rungs, status/evidence, `zoom_in_later` details).
   - an orientation section in a session note (no answer marker).
3. It stops and asks the learner to confirm/correct the overview. **No
   diagnostic, check, or fine calculation before that confirmation.**
4. Only after confirmation does it choose the next territory step. New
   territories start with `orientation` or `worked-example` notes; only after
   orientation does it create a `check` or `code` item via `study-writer`.
5. If the learner says "I don't know" / "no clue" / blank, that is placement
   evidence: go coarser or teach with orientation/worked example. Never respond
   with another fine question or a multi-part "Your turn".

### Activity kinds and keys

- Kinds: `orientation`, `worked-example`, `check`, `code`.
- Only `check` and `code` require an `<!-- answer:<item-id> -->` marker.
- `study-writer` writes hidden keys to `study/keys/<item-id>.md`. The main agent
  must not read the key; `study-grader` reads it itself.
- After grading: write feedback into the session note without revealing the key,
  append to `study/progress.md`, revise plan/map if needed, then give one next
  action.

### Files in the vault

- `AGENTS.md` — study-agent instructions (workflow, coarse-first gate, teaching
  style, subagents, status vocabulary).
- `.opencode/commands/{learn,grade}.md` — slash-command prompts.
- `.opencode/agents/study-*.md` — subagent prompts and permissions.
- `study/{goal,source,overview,plan,map,progress}.*`, `study/keys/`,
  `study/checks/`, `study/archive/`.
- `sessions/` — learner-facing notes; `sources/` — local cited source text.

## Recent fixes and gotchas

- Earlier ML prototype regression: the initial plan jumped straight into
  fine arithmetic-intensity calculations and generated a "Your turn" item after
  the learner said "no clue". Fixed by adding the coarse-first gate, rewriting
  `overview.md`/`plan.md`/`map.yaml`, introducing activity kinds, and superseding
  the fine-first item `q-7b3e9c2a` (key deleted from active state).
- `study-scout` initially hardcoded the CS249r source path. It now reads the
  source map `study/source.md` and inspects only local files listed there;
  otherwise it reports a missing source rather than treating model memory as a
  source. This is the only generalization made for the meta-ethics test.
- Prefetch/shutdown persistence: `study/queue/` + `study/queue/README.md`.
  Queue files have frontmatter `id/kind/territory/status/created_at/sources`;
  writer writes `.tmp-<id>` then renames; `/learn` and `/grade` ignore stale temp
  files, skip items already in a session note, and promote ready items once.
  T3 is currently queued as the working test of this mechanism.
- Answer scaffolds: every `check`/`code` answer section must include prefilled
  labelled blanks after the answer marker (`1:`, `2:`, `A1:`, `B(a):`, etc.)
  matching the question labels. T2 check and queued T3 check now have them.
- Attachments: `LearningVault/assets/` is the Obsidian attachment folder;
  `.gitignore` ignores `assets/`, `pdfs/`, `.trash/` so binary media does not
  bloat the vault git repo. Obsidian can still render them via `![[assets/...]]`.
- Low-burner backlog: `study-linker` subagent exists (read-only proposals) to
  propose wikilinks between SEP entries/notes; not yet run. Keep this behind the
  active study flow.
- Tidy-up: `/tidy` command (or saying "tidy up") runs
  `LearningVault/study/tools/tidy_note.py` on the current session note; it turns
  every prior `##` section into a collapsed Obsidian callout
  (`> [!note]- ...`) and leaves the newest section open, preserving content.
  Defaults to the newest `sessions/*.md`; idempotent. It is now the automatic
  default after every session-note write/append/promotion/grade.
- Status colors/priority: 🟢 `[!success]` pass/correct (≥0.90), 🟠
  `[!warning]` need review/partial (0.50–0.89), 🔴 `[!danger]` fail/not
  demonstrated/empty (<0.50). Same emoji/status in chat, note, and progress;
  unresolved red > unresolved orange > pending > new material. Grader returns
  `status: green|orange|red`; commands require colored callouts and priority.
- Chat style: minimal and conversational — no recap/summary of what the learner
  has done, no session status wrap-up after `/learn` or `/grade`; give short
  feedback and continue directly to the next step.
- The vault is shared across turns/agents. Before moving or rewriting vault
  files, list recent timestamps and preserve concurrent work; do not assume
  `study/` only contains files you created.
- Root `AGENTS.md` contains repository-development instructions for the
  Postgres backend/CLI; `LearningVault/AGENTS.md` is the actual study-agent
  instruction file.

## Repo state

- Repo: `/home/normativefact/projects/learning`, branch `main`.
- Local Postgres via `devenv` (`study_dev` + `study_test`), hardened core schema
  (`db/migrations/001_core_graph.sql`, `002_study_sync_role.sql` with RLS role
  split for `study_agent`/`study_writer`/`study_grader`/`study_sync`, frozen
  active items, `(concept, rung)` `requires` floors, `evidence.supersedes_id`),
  checksummed `scripts/db_bootstrap.py`, role-aware CLI (`scripts/study_db.py`),
  one-way importer (`scripts/import_vault_map.py`), read-only Markdown view
  renderer (`scripts/render_vault_views.py`), PDF→Markdown converter
  (`scripts/ingest_pdf.py`), and AnkiConnect sync bridge (`scripts/sync_anki.py`)
  are on `main`. Both `ml-systems` and `meta-ethics` maps are loaded in
  `study_dev` and rendered to `LearningVault/views/`. `blitzstein-hwang-c-1-and-2.pdf`
  is extracted to `LearningVault/sources/blitzstein-hwang-c-1-and-2.md`.
- `LearningVault/` (`/learn`, `/grade`, `AGENTS.md`, `study-planner`,
  `study-writer`, `study-grader`) is wired to `study_db.py`,
  `render_vault_views.py`, and `scripts/tidy_note.py` (with legacy
  `.study/keys/` fallback for in-flight pre-Postgres items like `q-8f3d2a7c`
  and `q-4e8b2a6f`).
- Obsidian vault cleaned to bare-bones visible folders (`sessions/`,
  `sources/` including `sources/pdfs/`, `views/`, plus `AGENTS.md`); internal
  study state lives hidden in `.study/`, and dead legacy files (`Learning Systems/`,
  `study/archive/`, `study/checks/`, `study/map.yaml`, `study/progress.md`)
  were removed.
- Retired Pilot 0 engine (`src/kb/`, `src/learnharness/`, `courses/`, legacy
  `docs/`, and 19 legacy test files) has been removed. Suite: 25 passing tests
  (+ 2 optional real-`map.yaml` skips) via `uv run --extra dev pytest -q`.
- `LearningVault/` is ignored by `.gitignore`; its workflow, notes, source
  copies, and archives are intentionally untracked.

## Next steps

1. For the active meta-ethics test: learner answers the T3 check
   `q-8f3d2a7c` (prefilled blanks 1–5, Crosscut item, Why) in
   `sessions/2026-12-15-metaethics.md` or in chat, then `/grade`. On passing T3,
   promote queued T4 orientation + check `q-4e8b2a6f` from `study/queue/` into
   the session note/chat.
2. Optional: say "tidy up" or `/tidy` to collapse all prior session-note
   sections into Obsidian callouts and leave only the newest section open.
3. Keep this handoff note updated as goals, workflow files, source files, or
   repo state change.
