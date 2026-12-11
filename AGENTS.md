# Instructions for agents working on this repository

This file is for agents that change the engine's code. The rules for the
*tutoring* agent that runs inside a learner's vault are in
`src/learnharness/resources/vault_template/AGENTS.md`, not here.

## Start here

1. Read `docs/CODEMAP.md`. It lists every module in one line and says which file
   to open for which question. Open only the files you need.
2. Each module starts with a docstring: what it does, what it must not do, and
   `cf.` pointers to related files. Follow the pointers instead of searching.
3. `docs/DESIGN.md` explains why the pedagogy works the way it does.

## Layering (enforced by `tests/test_layering.py`)

```
model        pure data types, no imports from other layers
pedagogy     pure decisions: imports model only
checking     answer checking (sympy): imports model only
notes        Obsidian note text in and out: imports model only
grading      grader prompt, runners, smoke checks, parsing: imports model only
discovery    web discovery: prompt, parse, fetch, verify: imports model and grading
store        files on disk: imports model only
engine       orchestration: the only layer that combines the others
mcp_server   thin MCP wrapper over engine.service
cli, vaultinit   command line and vault setup
```

If a change needs two layers to talk, it goes in `engine/`.

## Conventions

- Keep files under about 200 lines. Split by responsibility when they grow.
- Teaching decisions (thresholds, stage order) live in `pedagogy/`, and the
  wording the content writer sees lives in `pedagogy/briefs/*.md`. Do not hide
  either inside `engine/`.
- New module → add a line to `docs/CODEMAP.md` in the same change.
- Run `pytest` before committing.
