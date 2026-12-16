# learning

An agent-owned study system backed by a local PostgreSQL knowledge graph and an Obsidian vault (`LearningVault/`, git-ignored).

See [HANDOFF.md](HANDOFF.md) for current project state and active study progress.

## What's in this repo

- **`db/migrations/`** — Core PostgreSQL schema (`001_core_graph.sql`, `002_study_sync_role.sql`): concepts, rungs (`R0–R4`), typed edges (`contains`, `requires` prerequisite floors, `contrasts`, `generalizes`, `related`), append-only evidence with `supersedes_id`, items + hidden answer keys isolated by Postgres roles (`study_agent`, `study_writer`, `study_grader`, `study_sync`), and RLS-guarded `study_events`.
- **`scripts/db_bootstrap.py`** — Idempotent, SHA-256 checksummed migration runner.
- **`scripts/study_db.py`** — Role-aware JSON CLI for reading/writing the graph, items/keys, events, and computing cycle-safe prerequisite floors (`prereq-floor`).
- **`scripts/import_vault_map.py`** — One-way idempotent importer from `LearningVault/` `map.yaml` files into Postgres.
- **`scripts/render_vault_views.py`** — Read-only Obsidian Markdown view generator (`LearningVault/views/`) connecting strictly as `study_agent`.
- **`scripts/ingest_pdf.py`** — PDF → page-anchored, citable Markdown converter for `LearningVault/sources/`.
- **`scripts/sync_anki.py`** — AnkiConnect HTTP bridge (`status`, `push`, `pull`) connecting strictly as `study_sync` for opt-in `atomic` items.
- **`scripts/tidy_note.py`** — Session note section-collapsing helper for Obsidian.
- **`tests/`** — Schema, RLS, CLI, importer, view-renderer, PDF ingestion, and Anki sync tests against an isolated `study_test` database.

## Quick start

```bash
devenv up -d                                   # start local Postgres (study_dev + study_test)
uv run python scripts/db_bootstrap.py          # apply migrations to study_dev
uv run --extra dev pytest -q                   # run tests against study_test
```

Query the graph as `study_agent`:

```bash
uv run python scripts/study_db.py --role agent whoami
uv run python scripts/study_db.py --role agent concept-list
uv run python scripts/study_db.py --role agent prereq-floor meta-ethics:t4-arguments-evidence --rung 1
```
