# Instructions for agents working on this repository

This file is for agents changing the code in this repo. **For the current
project state — the live agent-owned study prototype in `LearningVault/`, the
retired Pilot 0 harness, and active goals — read `HANDOFF.md` first.** The
instructions for the *tutoring* agent that runs inside the learner's vault live
in `LearningVault/AGENTS.md` for the prototype (the old vault template is
`src/learnharness/resources/vault_template/AGENTS.md`).

## What this repository is

Two deliberately separate parts live side by side:

- **The knowledge database** (`src/kb/`): what is true about a subject. It holds
  concepts, the prereqs/unfolds graph, shared notation, finite case tables,
  resolution tiers (blocks, preserves, omits, bridge, witness), probes and
  sources. Maps are YAML. It knows nothing about learners.
- **The learning harness** (`src/learnharness/`): what a particular learner does
  next. It owns learner state, progression/policy/sequencing/fading, writer and
  grader briefs, answer checking, grading, generated items, the MCP server, and
  notes. It owns no subject truth beyond the projection it reads.

The dependency rule between them: `kb` must never import `learnharness`. The
harness reads a read-only projection of the database; nothing flows back at
runtime.

## The knowledge database (`kb`)

`src/kb/` is a standalone package with its own CLI:

```bash
kb validate PATH [PATH ...]   # schema + semantics checks; exit 1 on problems
kb project PATH [-o OUT]      # emit learnharness course YAML (validates first)
```

The sample map `src/kb/samples/conditional-probability.yaml` is the worked
prototype. The map schema and the meaning of a tier are written out in
`docs/KNOWLEDGE_DB.md`, and the design intent in `docs/DATABASE_DESIGN.md`.
Short version: each concept has finitely many cases, properties are functions
from cases to values, and a tier is a partition of the cases that preserves
exactly the properties constant on every block. The validator recomputes this
mechanically, so it rejects false claims about what a tier preserves or omits.

The seam is `src/kb/project.py`: it emits the course YAML shape that
`learnharness.store.courses` already parses. Maps are edited by hand as YAML
and reviewed as a git diff. Nothing writes to the database at runtime.

## What stays in the harness

Learner state, stall logs, attempts, grades and notes belong to
`learnharness`, not `kb`. If learner experience suggests a map is wrong or
missing a distinction, the result is an offline edit to the map YAML reviewed
as a git diff, then re-projected. The database never learns who is studying it.

## Start here

1. Read `docs/CODEMAP.md`. It lists every module in one line and says which file
   to open for which question. Open only the files you need.
2. Each module starts with a docstring: what it does, what it must not do, and
   `cf.` pointers to related files. Follow the pointers instead of searching.
3. `docs/DESIGN.md` explains why the pedagogy works the way it does.
4. `docs/KNOWLEDGE_DB.md` and `docs/DATABASE_DESIGN.md` cover the database side.

## Layering for the harness (enforced by `tests/test_layering.py`)

```
model        pure data types, no imports from other layers
pedagogy     pure decisions: imports model only
checking     code-based answer checks (sympy): imports model only
notes        Obsidian note text in and out: imports model only
grading      grader prompt, runners, parsing: imports model only
discovery    web discovery: prompt, parse, fetch, verify: model and grading
store        files on disk: imports model only
engine       orchestration: the only layer that combines the others
mcp_server   thin MCP wrapper over engine.service
cli, vaultinit   command line and vault setup
```

If a change needs two layers to talk, it goes in `engine/`. `kb` is not a
harness layer and must never import `learnharness`.

## Conventions

- Keep files under about 200 lines. Split by responsibility when they grow.
- Teaching decisions (thresholds, stage order, activity policy) live in
  `pedagogy/`, and the wording the content writer sees lives in
  `pedagogy/briefs/*.md`. Do not hide either inside `engine/`.
- New module → add a line to `docs/CODEMAP.md` in the same change.
- Run tests with `uv run --extra dev pytest -q` before committing.
