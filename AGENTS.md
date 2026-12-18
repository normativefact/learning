# Instructions for agents working on this repository

This file is for agents changing code in this repo. **Read `HANDOFF.md` first**
for the current project state, active vault progress, and roadmap. The tutoring
agent instructions live separately in `LearningVault/AGENTS.md` (untracked).

## Repository layout

- `db/migrations/` — PostgreSQL core knowledge graph, evidence, items/keys,
  event, FSRS review state, and FIRe lifecycle state schema (`001_core_graph.sql`,
  `002_study_sync_role.sql`, `003_fsrs_review_state.sql`,
  `004_fire_lifecycle_state.sql`) with role-level key isolation and RLS.
- `agent_specs/` — canonical harness-agnostic subagent prompts, slash commands,
  and model/effort profiles (`profiles.yaml`), compiled into both
  `LearningVault/.claude/` and `LearningVault/.opencode/` via
  `scripts/sync_agent_configs.py`.
- `domain_specs/` & `methods/` — Layer 2 declarative YAML registries for
  per-domain defaults and learning method contracts (strictly outside
  `.opencode/` and `.claude/`).
- `scripts/sync_agent_configs.py` — compiles `agent_specs/` into Claude Code
  (`.claude/agents/`, `.claude/commands/`, `.claude/settings.json`, `CLAUDE.md`)
  and OpenCode (`.opencode/agents/`, `.opencode/commands/`) with profile
  switching and `--check` drift verification.
- `scripts/db_bootstrap.py` — idempotent checksummed migration runner.
- `scripts/study_db.py` — thin, role-aware JSON CLI (`study_agent`,
  `study_writer`, `study_grader`; never superuser) with cycle-safe
  `prereq-floor` traversal and `due-reviews`.
- `scripts/import_vault_map.py` — one-way idempotent importer from
  `LearningVault/` `map.yaml` files into Postgres.
- `scripts/render_vault_views.py` — read-only Obsidian Markdown view renderer
  (`index.md`, `<domain>/map.md`, `<domain>/progress.md`) connecting strictly as
  `study_agent`.
- `scripts/render_diagram.py` — Computer Modern LaTeX-styled matplotlib diagram
  renderer (ephemeral `/tmp/study-diagrams/` by default; opt-in vault save).
- `scripts/render_drill.py` — interactive, self-contained HTML fluency drill
  renderer (`/tmp/study-drills/`, T3 Code `html_render` + browser compatible).
- `scripts/flashcard_lint.py` & `scripts/publish_flashcards.py` — atomic
  flashcard linter and one-shot Postgres + AnkiConnect publisher.
- `scripts/ingest_pdf.py` — converts PDFs into page-anchored, citable Markdown
  under `LearningVault/sources/`.
- `scripts/sync_anki.py` — AnkiConnect HTTP bridge (`status`, `push`, `pull`)
  connecting strictly as `study_sync` for opt-in `atomic` items (arbitrary
  labels, tip-of-tongue definitions, symbols, syntax, formulas; 5s cards,
  standard FSRS 0.85–0.90).
- `scripts/fsrs_scheduler.py` — background Postgres FIRe-on-FSRS-6 scheduler
  (`sync`, `status`, `due`, `set-lifecycle`) connecting strictly as
  `study_scheduler` for relational (`non_atomic`) `(concept, rung)` retention
  checks (desired retention 0.70–0.80, default 0.75; top-down batched due queue).
- `scripts/spec_registry.py` — validator and resolver (`validate`,
  `list-domains`, `list-methods`, `resolve`) for `domain_specs/` and `methods/`.
- `scripts/eval_telemetry.py` — read-only retention telemetry evaluator
  (`report`, `check-drift`) connecting strictly as `study_agent`.
- `scripts/tidy_note.py` — collapses prior `##` sections of a session note into
  Obsidian callouts, leaving only the newest section open.
- `tests/` — schema, RLS, CLI, importer, and renderer tests running strictly
  against `study_test` (never `study_dev`).
- `LearningVault/` — git-ignored live Obsidian vault and OpenCode study loop.
  **Never read `LearningVault/.study/keys/` and never edit `LearningVault/`
  unless explicitly asked.**

## Scheduling boundaries & lifecycle

- **Anki (atomic) vs. Postgres (relational):** Anki handles atomic items
  (labels, definitions, symbols, syntax, formulas) with standard FSRS
  0.85–0.90. Postgres handles relational concepts (dependencies, mechanisms,
  preserves/omits boundaries, contrasting cases, multi-step problems) with
  FIRe-on-FSRS at 0.70–0.80 and higher initial stability.
- **FIRe propagation:** Fractional stability credit
  `S_new = S_old + w * (S_full - S_old)` propagates down encompassing/`requires`
  edges and lower rungs (guarded by `R_C < 0.92`); failure knockback reopens
  subsumed children on parent failure; due reviews are top-down batched.
- **`review_state.lifecycle_state`:** `active` (FSRS scheduled, top-down
  batched), `subsumed` (covered by mastered higher rungs or parents with
  `sum(w) >= 1.0`, hidden from explicit queue), `dormant` (finished goal frozen
  via `fsrs_scheduler.py set-lifecycle --domain <d> --state dormant`, passive
  retrievability tracking).
- **Active-only review default:** Never schedule re-reads or passive recall;
  always ask for predictions with reasoning, edge-case solving, or
  comparisons/contrasting cases.

## Conventions

- Keep scripts clean and modular; zero tutoring/pedagogy logic inside
  `study_db.py`.
- Never connect to Postgres as superuser from runtime study scripts; always
  connect directly as `study_agent`, `study_writer`, or `study_grader`.
- Never run destructive tests against `study_dev`; tests must assert
  `current_database() == 'study_test'`.
- Run `uv run --extra dev pytest -q` before committing.
