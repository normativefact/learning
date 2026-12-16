# learning

An **agent-owned study system** backed by a local **PostgreSQL knowledge graph**, **FIRe-on-FSRS-6 spaced retrieval** (relational concepts in Postgres, optional atomic flashcards via AnkiConnect), **decoupled Layer 2 learning specs**, and an **Obsidian vault** (`LearningVault/`) as a clean read-only dashboard + session workspace.

---

## Architecture at a Glance

```mermaid
flowchart LR
    U["Learner (Chat + Obsidian)"] <--> L["OpenCode Study Agent (/learn, /grade)"]
    L -->|"study_agent / writer / grader"| CLI["scripts/study_db.py"]
    CLI <--> PG[("PostgreSQL (study_dev)\nGraph + Items + Keys + Events")]

    PG -->|"read-only render"| MD["LearningVault/views/\n(map.md, progress.md)"]
    PG <-->|"opt-in atomic items"| ANKI["Anki via AnkiConnect\n(scripts/sync_anki.py)"]
    PG <-->|"relational concepts"| FSRS["Postgres FIRe-on-FSRS-6 Scheduler\n(scripts/fsrs_scheduler.py)"]
    SPEC["domain_specs/ + methods/\n(outside .opencode/)"] -.->|"resolved at runtime"| L
    PG -->|"retention outcomes"| EVAL["scripts/eval_telemetry.py"]
```

- **PostgreSQL is the source of truth** for concepts, rungs (`R0–R4`), typed edges (including cycle-safe `requires` prerequisite floors), append-only evidence, items + hidden answer keys, graded events, and FIRe + FSRS review state.
- **Anki vs. Postgres boundary:** **Anki** holds atomic items—arbitrary labels, tip-of-tongue definitions, symbols, syntax, and formulas—with 5s cards and standard FSRS at 0.85–0.90 desired retention. **Postgres** holds relational concepts—dependencies, mechanisms, preserves/omits boundaries, contrasting cases, and multi-step problems—scheduled with FIRe-on-FSRS at 0.70–0.80 desired retention (default 0.75) and higher initial stability.
- **FIRe-on-FSRS-6 scheduler:** Background scheduler applies Fractional Implicit Repetition on top of FSRS-6. Fractional stability credit `S_new = S_old + w * (S_full - S_old)` propagates down encompassing/`requires` edges and lower rungs (guarded by `R_C < 0.92`); failure knockback reopens subsumed children on parent failure; due reviews are served top-down in batches (repetition compression).
- **Lifecycle state** (`review_state.lifecycle_state`): `active` (FSRS-scheduled, top-down batched), `subsumed` (covered by mastered higher rungs or mastered parents with `sum(w) >= 1.0`, hidden from the explicit queue), and `dormant` (finished goal frozen via `fsrs_scheduler.py set-lifecycle --domain <d> --state dormant`, passive retrievability tracking).
- **Active-only review default:** Never schedule re-reads or passive recall; always ask for predictions with reasoning, edge-case solving, or comparisons/contrasting cases.
- **Role-level key isolation & RLS:** Runtime scripts never connect as superuser. `study_agent` cannot read `item_keys` or insert `grade` events; `study_writer` authors items/keys; `study_grader` reads keys and logs grades; `study_sync` syncs opt-in Anki items; `study_scheduler` maintains `review_state`.
- **Chat is the interface; files are memory:** Run OpenCode inside `LearningVault/` with `/learn` and `/grade`. Obsidian `views/` is regenerated read-only Markdown.
- **Decoupled Layer 2 specs:** Per-domain defaults (`domain_specs/*.yaml`) and declarative learning methods (`methods/*.yaml`) live at the repo root—outside `.opencode/`—and are evaluated against real retention outcomes via `scripts/eval_telemetry.py`.

---

## Quick Start

### 1. Start local PostgreSQL & apply migrations

Requires [`devenv`](https://devenv.sh/) (provides PostgreSQL with `study_dev` and `study_test`) and [`uv`](https://docs.astral.sh/uv/).

```bash
devenv up -d                                   # start local Postgres (study_dev + study_test)
uv run python scripts/db_bootstrap.py          # apply checksummed migrations to study_dev
uv run --extra dev pytest -q                   # run full test suite against study_test
```

### 2. Open the Obsidian vault & start studying

1. Open `LearningVault/` as a vault in **Obsidian** and read [LearningVault/START_HERE.md](LearningVault/START_HERE.md).
2. A **Meta-Ethics** demo showcase is included so you can browse a real session note, grounded SEP sources, and rendered `views/meta-ethics/` dashboards right away.
3. **First-time users:** Follow the short removal steps in [LearningVault/START_HERE.md](LearningVault/START_HERE.md) to clear the Meta-Ethics demo and start your own topic.
4. Launch **OpenCode** inside `LearningVault/` and run `/learn` (and `/grade` after answering checks).

---

## Repository Layout

| Path | Description |
|---|---|
| `db/migrations/` | Core schema (`001_core_graph.sql`), Anki sync role (`002_study_sync_role.sql`), FSRS review state (`003_fsrs_review_state.sql`), and FIRe lifecycle state (`004_fire_lifecycle_state.sql`). |
| `domain_specs/` & `methods/` | Layer 2 declarative YAML registries for per-domain defaults and learning method contracts (strictly outside `.opencode/`). |
| `LearningVault/` | Obsidian vault + OpenCode `/learn`, `/grade`, `/tidy` loop with the Meta-Ethics demo showcase (personal keys, PDFs, and `.obsidian` user prefs are git-ignored). |
| `scripts/db_bootstrap.py` | Idempotent, SHA-256 checksummed migration runner. |
| `scripts/study_db.py` | Thin, role-aware JSON CLI (`study_agent`, `study_writer`, `study_grader`) with `prereq-floor` and `due-reviews`. |
| `scripts/render_vault_views.py` | Read-only Obsidian Markdown view renderer (`LearningVault/views/`) connecting strictly as `study_agent`. |
| `scripts/fsrs_scheduler.py` | Background Postgres FIRe-on-FSRS-6 scheduler (`sync`, `status`, `due`, `set-lifecycle`) connecting strictly as `study_scheduler` for relational (`non_atomic`) concepts. |
| `scripts/sync_anki.py` | AnkiConnect HTTP bridge (`status`, `push`, `pull`) connecting strictly as `study_sync` for opt-in `atomic` items. |
| `scripts/spec_registry.py` | Validator and resolver (`validate`, `list-domains`, `list-methods`, `resolve`) for `domain_specs/` and `methods/`. |
| `scripts/eval_telemetry.py` | Read-only retention telemetry evaluator (`report`, `check-drift`) connecting strictly as `study_agent`. |
| `scripts/ingest_pdf.py` | Converts PDFs into page-anchored, citable Markdown under `LearningVault/sources/`. |
| `scripts/import_vault_map.py` | One-way idempotent importer from legacy `map.yaml` files into Postgres. |
| `scripts/tidy_note.py` | Collapses prior `##` sections of a session note into Obsidian callouts, leaving the newest section open. |
| `tests/` | Schema, RLS, CLI, importer, view-renderer, PDF ingestion, Anki sync, FSRS, and Layer 2 telemetry tests (strictly against `study_test`). |

---

## Common CLI Commands

```bash
# Graph & prerequisite floors (study_agent)
uv run python scripts/study_db.py --role agent whoami
uv run python scripts/study_db.py --role agent concept-list
uv run python scripts/study_db.py --role agent prereq-floor meta-ethics:t4-arguments-evidence --rung 1
uv run python scripts/study_db.py --role agent due-reviews --limit 5

# Background FIRe-on-FSRS-6 sync & status (study_scheduler)
uv run python scripts/fsrs_scheduler.py sync
uv run python scripts/fsrs_scheduler.py status
uv run python scripts/fsrs_scheduler.py set-lifecycle --domain meta-ethics --state dormant

# Render read-only Obsidian views (study_agent)
uv run python scripts/render_vault_views.py --out LearningVault/views

# Layer 2 specs & retention telemetry
uv run python scripts/spec_registry.py validate
uv run python scripts/spec_registry.py resolve meta-ethics
uv run python scripts/eval_telemetry.py report --format markdown
uv run python scripts/eval_telemetry.py check-drift

# Optional: convert a local PDF to page-anchored Markdown
uv run python scripts/ingest_pdf.py path/to/book.pdf --out LearningVault/sources/book.md

# Optional: AnkiConnect sync for opt-in atomic items (requires Anki + AnkiConnect)
uv run python scripts/sync_anki.py status
uv run python scripts/sync_anki.py push --dry-run
```
