# Handoff note for LLMs

Last updated: 2026-12-15 21:10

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
- The old `learnharness`/`kb` packages and `docs/PILOT.md` describe the retired
  Pilot 0/prototype-kit era. They remain in the repo as history/reference; do
  not revive `learn proto` or `pilot/vault` as the study loop.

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
- At the time of this note, active meta-ethics state has `goal.md` and
  `source.md` but no `overview.md`, `plan.md`, `map.yaml`, `progress.md`, or
  active session note yet. The next `/learn` should create the coarse overview
  and stop for confirmation, per the gate below.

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
- The vault is shared across turns/agents. Before moving or rewriting vault
  files, list recent timestamps and preserve concurrent work; do not assume
  `study/` only contains files you created.
- Root `AGENTS.md` contains repository-development instructions for the old
  `kb`/`learnharness` code; `LearningVault/AGENTS.md` is the actual study-agent
  instruction file.

## Repo state

- Repo: `/home/normativefact/projects/learning`, branch `main`.
- Recent commits: `e5dd71a` removed the manual prototype kit; `2edb5f6`
  removed the overengineered pilot. The Python test suite passed earlier after
  the proto removal: 127 tests.
- `LearningVault/` is ignored by `.gitignore`; its workflow, notes, source
  copies, and archives are intentionally untracked.
- The old `src/kb/` and `src/learnharness/` code remains for reference; the
  prototype does not call it.

## Next steps

1. For the active meta-ethics test: run `/learn` from `LearningVault/` and let
   it create `study/overview.md`, `plan.md`, `map.yaml`, and an orientation
   session note. Review the coarse output before confirming it.
2. Keep this handoff note updated as goals, workflow files, source files, or
   repo state change.
