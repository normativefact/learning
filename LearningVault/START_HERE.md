# Start Here — LearningVault

This Obsidian vault is the interactive frontend for the **agent-owned study system** in the parent repository. Open this folder as a vault in **Obsidian**, and run **Claude Code** or **OpenCode** from `LearningVault/` using `/learn`, `/grade`, and `/drill`.

---

## Demo Showcase Included: Meta-Ethics

This vault ships with a working **Meta-Ethics** demo so you can inspect the full workflow right away:

- `sessions/2026-12-15-metaethics.md` — example session note with collapsed orientations, checks, and colored grade callouts (`🟢` / `🟠` / `🔴`).
- `sources/philosophy/` — local Markdown copies of Stanford Encyclopedia of Philosophy entries used for grounded citations.
- `views/meta-ethics/` — read-only Obsidian dashboards (`map.md` with Mermaid territory graph + prerequisite floors, and `progress.md`) rendered from PostgreSQL.
- `.study/` — hidden working state (`goal.md`, `source.md`, `overview.md`, `plan.md`, `queue/`).

---

## First-Time Setup: Remove the Demo & Start Your Own Topic

Once you've looked around and want to study your own subject instead of Meta-Ethics:

1. **Remove the demo files** (from the repo root):
   ```bash
   rm -rf LearningVault/sessions/2026-12-15-metaethics.md \
          LearningVault/sources/philosophy \
          LearningVault/views/meta-ethics \
          LearningVault/.study/overview.md \
          LearningVault/.study/plan.md
   ```
2. **Add your own local sources** under `LearningVault/sources/` (Markdown `.md` files; if you have a PDF, convert it first with `uv run python scripts/ingest_pdf.py <file.pdf> --out LearningVault/sources/<name>.md` — PDFs stay git-ignored).
3. **Clear or replace `.study/goal.md` and `.study/source.md`** (or simply delete them — `/learn` will talk through your goal in chat and create them for you).
4. **Start Postgres & migrate** (from the repo root):
   ```bash
   devenv up -d
   uv run python scripts/db_bootstrap.py
   ```
5. **Run `/learn` in Claude Code or OpenCode** from inside `LearningVault/`:
   - The agent will clarify your goal, build a coarse overview + knowledge graph in Postgres, render `views/`, and guide you one check at a time.
   - Use `/grade` after answering a check (in chat or in the session note), `/drill` for interactive barebones fluency warmups, and `/tidy` to collapse older sections.

---

## Vault Layout

| Folder / File | Purpose |
|---|---|
| `START_HERE.md` | This guide (safe to delete once you're set up). |
| `AGENTS.md` / `CLAUDE.md` | Study-agent instructions (shared by Claude Code, OpenCode, and other agents). |
| `sessions/` | Learner-facing session notes and answers. |
| `sources/` | Local source Markdown files (PDFs live in `sources/pdfs/`, git-ignored). |
| `views/` | **Read-only** Obsidian dashboards rendered from Postgres (`render_vault_views.py`). Do not hand-edit. |
| `.study/` | Hidden study state (`goal.md`, `source.md`, `overview.md`, `plan.md`, `queue/`, legacy `keys/`). |
| `.claude/` & `.opencode/` | Generated slash commands (`/learn`, `/grade`, `/drill`, `/tidy`) and subagent prompts (`study-scout`, `study-planner`, `study-writer`, `study-flashcards`, `study-grader`, `study-linker`), synced from `../agent_specs/` via `../scripts/sync_agent_configs.py`. |
