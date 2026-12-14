# Pilot 0: conditional probability, end to end

Status: proposed. Companion to `docs/DATABASE_DESIGN.md` (the design) and
`docs/KNOWLEDGE_DB.md` (the seam). Timebox: about two focused days of agent
work plus one short study session (30-45 min).

## The question

We have a validated database prototype (`src/kb/`) and a tutoring harness
(`src/learnharness/`) that has never read a tier. This pilot pushes one small,
real slice through the entire path so we can look at actual artifacts instead of
arguing about the design. It should answer:

1. Does a real concept survive the finite-case treatment? Can conditional
   probability and independence be written as cases, properties, and honest
   tier chains without fudging, and does the validator catch what we would
   otherwise gloss over?
2. What does authoring actually cost with an agent in the repo and one source?
   Wall time, validator failures, number of diffs.
3. Does tier-aware briefing change what the writer generates? Compare one item
   per tier for the same concept.
4. Does the seam hold? `kb` never imports the harness; harness changes stay
   inside one adapter, a tier field, and brief wiring.
5. Does a real study session produce a useful stall entry and a justified
   offline map edit?

## Scope

**In**

- One map: `conditional-probability-slice`, two concepts.
  - `conditional-probability`: 3 tiers, 6 cases, 4 properties, ~6 probes.
  - `independence`: 2 tiers, 4 cases, 2 properties, ~4 probes.
  - Source: Blitzstein & Hwang, *Introduction to Probability*, Ch. 2, if a copy
    is available; otherwise the closest open text, with anything unsupported
    marked `inferred`. Never invent a quote or an offset.
- Only the schema v0 pieces the pilot needs: `schema_version`, map `sources`
  registry, structured probes with verifiers (`exact`, `sympy`, `numeric`,
  `choice`, `rubric`), claim-level provenance and `gamma`, notation `type`,
  `question_types`. (Gap-list items 1-3 in the database design.)
- Tier-aware seam: `kb/view.py` (`ConceptView`, `TierView`, `BridgeView`,
  `writer_view`, `check_view`), `learnharness/store/kb.py` as the only harness
  module importing `kb`, lookup order `<vault>/knowledge/` -> `courses/` ->
  packaged, tier-aware writer brief, `TopicRecord.tier` (default 0).
- A minimal tier-advance rule for the pilot: when an activity whose check
  targets the tier's bridge property is graded at or above the existing pass
  threshold, the record's tier advances by one; otherwise it stays. No
  scheduler or mastery-model redesign.
- The harness workspace is `pilot/vault/` (config, map, courses, OpenCode
  config). Session notes are the only files written into the learner's real
  vault: `sessions_dir` in `pilot/vault/learn.toml` points at
  `LearningVault/sessions/`. No harness config lives in `LearningVault/`.
- One real study session run by the user through the normal `/learn` loop, and
  one map revision made offline from a logged stall.
- A short report: `docs/PILOT_REPORT.md`.

**Out**

- Extraction or generation pipelines, bulk textbook ingestion, a 25-node slice.
- Learner-state model changes beyond the single `tier` field, curriculum MDP,
  interleaving, Anki, multi-map imports, migrations.
- Anything under `LearningVault/` (excluded from git for now).

## Artifacts to produce

| # | Artifact | Where |
| --- | --- | --- |
| 1 | Pilot map (hand-authored, source-grounded) | `pilot/vault/knowledge/conditional-probability.yaml` |
| 2 | Validation output incl. `gamma` per concept | captured in the report |
| 3 | Projected course YAML | `pilot/vault/courses/conditional-probability-slice.yaml` (via `kb project`) |
| 4 | Writer view JSON at each tier | `pilot/artifacts/writer-view-tier{0,1,2}.json` |
| 5 | One generated item per tier, side by side | `pilot/artifacts/items/` |
| 6 | Study session note | `pilot/vault/sessions/<date>.md` |
| 7 | Stall entry + before/after map diff | `pilot/artifacts/stall-log.md` + the commit |
| 8 | Evaluation memo | `docs/PILOT_REPORT.md` |

## Work packages

Order matters; each gate is checkable.

**WP1 - Schema v0 subset in `src/kb/` (0.5 day).**
Add the fields and validators listed in scope, with tests for each rule
(`schema_version`, strict kind/id checks, verifier shape, sympy `expr` parses,
case-pinned verifier agrees with the property table, provenance path resolves,
alignment valid, `gamma` computed, notation `type` agreement, warnings under
`--strict`). Add `kb report` or `kb validate --report` printing `gamma`.
Gate: `uv run kb validate` passes on the sample and on the new pilot map;
`uv run --extra dev pytest -q` green.

**WP2 - Author the pilot map (0.5 day).**
Copy the sample shape into the fresh pilot vault, then redo it properly: cases
with sources, properties with exact values, tiers with declared
preserves/omits, bridges with real witness pairs, at least one machine-checkable
verifier per tier plus one rubric probe, provenance claims with quotes or
`inferred`. Run `kb validate` after every change. Deliberately introduce one
lie (for example move `joint` into tier 0 `preserves`) and record the error
message as evidence the validator has teeth. Mark each probe as targeting a
tier and, where relevant, a bridge property.
Gate: zero errors; every concept has `gamma >= 0.6` or an explicit accepted
`inferred` list.

**WP3 - Tier-aware seam (0.5 day).**
Implement `kb/view.py` as specified in the database design (section 6). Add
`learnharness/store/kb.py`; route `load_course` through it; pass the tier view
into the writer brief input; add `TopicRecord.tier` and the advance rule; keep
all `kb` imports inside `store/kb.py`. Tests: `writer_view` contains no
verifier answers or rubric text; tier 0 and tier 1 views differ and both are
free of other tiers' answers; projection to `Course` still loads; layering test
still passes.
Gate: full test suite green; `grep -r "import kb" src/learnharness` shows only
`store/kb.py`.

**WP4 - Run the study session (user, 30-45 min).**
Build the pilot service on the fresh vault, start the session agent as usual,
and complete at least three graded activities so the tiers move: one tier-0
item, one tier-1 item, one tier-2 or bridge-targeted item. Use the normal
`/learn` and `/grade` loop. When the user hesitates or misses, record a stall
entry in the format from the compiler note (concept, tier, failure mode from
the closed vocabulary, context, timestamp).
Gate: session note with three graded activities and at least one stall entry.

**WP5 - Revise from the stall (0.25 day).**
Take the stall entry and apply the revision operator: map its failure mode to
a concrete candidate edit (for example add a missing case, fix a witness, split
a bridge property, sharpen a probe, or correct notation). Make the edit in the
YAML, re-run `kb validate`, re-project the course, and commit before and after.
Gate: validator passes; the report names the failure mode, the edit, and why.

**WP6 - Write `docs/PILOT_REPORT.md` (0.25 day).**
Answer the five opening questions with the numbers and artifacts, not
impressions. Include the side-by-side generated items, the validator output,
the stall and diff, and a decision: what to build next, what to change in the
schema, what to drop.

## What to record

- Authoring: wall time, agent turns if visible, validator failures by rule,
  number of map diffs; the deliberate-lie error message.
- Provenance: `gamma` per concept, count of `inferred` claims, count of quotes
  with character intervals.
- Tier-aware effect: for each generated item, does it stay inside its tier's
  `preserves`? Does it ask for something only preserved at a later tier? Does
  it use the bridge witness? Judge each 0-2 with a one-line reason.
- Study: activities attempted, scores per tier, time on task, stalls by failure
  mode.
- Seam: `git diff --stat` for harness changes (target: at most ~150 changed
  lines across at most 4 files), and the `kb` import audit.

## Success criteria

Hard (pilot fails if any is missing):

- Pilot map validates with zero errors and honest `gamma`.
- The projected course loads in the harness and a real session completes at
  least one tier, using a real grader if one is configured.
- `kb` still imports no harness code; only `store/kb.py` imports `kb`.
- Tier-aware briefs differ across tiers and leak no verifier answers.
- At least one stall is logged and at least one map edit is driven by it and
  re-validates.

Soft (signals to read, not pass/fail):

- A tier-0 item does not test a property that is only preserved at tier 2.
- Authoring two concepts with full tiers and probes fits in the timebox.

## Pivot signals

- If authoring two concepts with honest cases takes more than a day, the case
  model is too heavy for authors: simplify the per-concept table before scaling
  to 25 nodes.
- If the writer ignores the tier view even when it is in the brief, the brief
  wiring or the wording needs redesign before adding more concepts.
- If the generated items are indistinguishable across tiers, the tier view is
  not reaching the prompt in a usable form.

## Choices to settle at kickoff

- Source text available for exact quotes (Blitzstein & Hwang Ch. 2 or open
  replacement).
- Grader runner(s) for the session (for example tutor in Claude Code, grade
  with Codex), or MockRunner for a dry run first.
- Whether `learn.toml` in the pilot vault points `course` at the projected map
  id (`conditional-probability-slice`).
