# Instructions for agents working on this repository

This file is for agents changing code in this repo. **Read `HANDOFF.md` first**
for the current project state, active vault progress, and roadmap. The tutoring
agent instructions live separately in `LearningVault/AGENTS.md` (untracked).

## Repository layout

- `db/migrations/` — PostgreSQL core knowledge graph, evidence, items/keys,
  event, and FSRS review state schema (`001_core_graph.sql`,
  `002_study_sync_role.sql`, `003_fsrs_review_state.sql`) with role-level key
  isolation and RLS.
- `domain_specs/` & `methods/` — Layer 2 declarative YAML registries for
  per-domain defaults and learning method contracts (strictly outside
  `.opencode/`).
- `scripts/db_bootstrap.py` — idempotent checksummed migration runner.
- `scripts/study_db.py` — thin, role-aware JSON CLI (`study_agent`,
  `study_writer`, `study_grader`; never superuser) with cycle-safe
  `prereq-floor` traversal and `due-reviews`.
- `scripts/import_vault_map.py` — one-way idempotent importer from
  `LearningVault/` `map.yaml` files into Postgres.
- `scripts/render_vault_views.py` — read-only Obsidian Markdown view renderer
  (`index.md`, `<domain>/map.md`, `<domain>/progress.md`) connecting strictly as
  `study_agent`.
- `scripts/ingest_pdf.py` — converts PDFs into page-anchored, citable Markdown
  under `LearningVault/sources/`.
- `scripts/sync_anki.py` — AnkiConnect HTTP bridge (`status`, `push`, `pull`)
  connecting strictly as `study_sync` for opt-in `atomic` items.
- `scripts/fsrs_scheduler.py` — background Postgres FSRS-6 scheduler (`sync`,
  `status`, `due`) connecting strictly as `study_scheduler` for `non_atomic`
  `(concept, rung)` retention checks.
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

## Conventions

- Keep scripts clean and modular; zero tutoring/pedagogy logic inside
  `study_db.py`.
- Never connect to Postgres as superuser from runtime study scripts; always
  connect directly as `study_agent`, `study_writer`, or `study_grader`.
- Never run destructive tests against `study_dev`; tests must assert
  `current_database() == 'study_test'`.
- Run `uv run --extra dev pytest -q` before committing.
