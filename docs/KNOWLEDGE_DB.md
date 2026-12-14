# The knowledge database and the learning harness

Two things, deliberately separate:

- **The database** (`src/kb/`, maps in YAML) — what is true about a subject:
  concepts, prerequisite graph, shared notation, resolution tiers with their
  preserves/omits/bridges/witnesses, probes, provenance. Versioned, validated,
  no learner in it.
- **The learning harness** (`src/learnharness/`) — what a particular learner does
  next: stage, mastery, activity choice, generated items, answer keys, grading,
  notes, attempts, disputes. No subject truth in it beyond the projection it reads.

The split is a dependency rule: `kb` never imports `learnharness`. The harness
reads a read-only view of the database. Nothing flows back at runtime.

## Where the seam already is

`learnharness/model/topics.py` + `store/courses.py` + `courses/*.yaml` are the
embryonic database: a flat topic list with `id`, `title`, `kind`, `prereqs`,
`summary`, `sources`, `question_types`. That is the only knowledge the harness
consumes today:

| Harness consumer | Field it reads |
| --- | --- |
| `pedagogy/sequencing.py` | `prereqs`, course order |
| `pedagogy/progression.py` | `kind` (fact / concept / procedure) |
| `pedagogy/briefs/*.md` (writer) | `title`, `summary`, `sources` |
| `engine/service.py` (`status`) | `id`, `title` |

The compiled map is a strict superset. It adds tiers, notation, cases,
properties, bridges, witnesses, probes. None of those belong in the engine's
model; they are database rows.

## Ownership

| Owned by the database (`kb`) | Owned by the harness (`learnharness`) |
| --- | --- |
| Concept graph, prereqs, unfolds_into | Stage, mode, mastery, fade level |
| Notation signature | Activity kind and selection policy |
| Cases, properties, tiers, bridges, witnesses | Generated items, keys, rubrics, checks |
| Probes and verifier specs (content) | Attempts, grades, disputes, session |
| Sources and provenance | Notes in the vault, schedule |
| Validation and projection | LLM calls for writer / grader / checker |

Rule of thumb: if it would be the same for every learner, it is database. If it
changes when a learner answers a question, it is harness.

## The seam

`kb/project.py` emits the existing course YAML shape (`to_course_yaml`), which
`learnharness.store.courses.parse_course` loads unchanged. That is stage 1 and
is covered by `tests/test_kb.py`.

Stage 2 is a wider read-only adapter: the writer brief for a concept at tier `k`
receives that tier's `preserves`, `omits`, bridge property, witness pair, the
concept's notation, and probe seeds. The harness still owns how an activity is
chosen and graded. The database never learns who is studying it.

Stall logs and revisions stay in the harness. If a stall implies a map edit,
that is an offline edit to the YAML reviewed as a diff — the same loop as code.

## Map file shape

See `src/kb/samples/conditional-probability.yaml`. Semantics are finite on
purpose so validation is mechanical, not editorial:

- `cases`: the instances a concept is about (`Omega_v`). Each property has a
  value for every case. Values should be exact (quoted strings avoid float and
  bool/int ambiguity).
- `properties`: questions with a definite answer on each case, i.e. functions
  `case -> value`.
- `tiers`: ordered coarsest to finest. Each has `blocks`, a partition of the
  cases: the equivalence classes that tier refuses to distinguish.
- `preserves` / `omits`: the properties constant on every block, and the rest.
  The validator recomputes both from `blocks` and the value table; declaring a
  non-descending property under `preserves` fails.
- `bridge`: on every tier except the finest, `{property, witness}`. The witness
  pair must sit in one block of this tier, be split by the next tier, give two
  different values on `property`, and `property` must descend at the next tier.
- `notation`: `{symbol, meaning}`. A symbol reused in another concept must have
  the same meaning.
- `prereqs` and `unfolds_into`: must reference existing concepts and be acyclic.

`kb validate` checks all of the above. The mathematics behind it is in the vault
note `Learning Systems/JIT Math — Quotients and Resolution Tiers.md`.

## Commands and layout

```
kb validate PATH [PATH ...]        # schema + semantics checks; exit 1 on problems
kb project PATH [-o OUT]           # emit the learnharness course YAML (validates first)
```

- `src/kb/model.py` — pure dataclasses (`KnowledgeMap`, `Concept`, `Tier`, ...)
- `src/kb/load.py` — YAML to model
- `src/kb/semantics.py` — `descending`, `failing_block` on the finite model
- `src/kb/validate.py` — all well-formedness checks
- `src/kb/project.py` — map to course YAML
- `src/kb/cli.py` — `kb` entry point
- `src/kb/samples/` — prototype slice

Production maps are meant to live in `<vault>/knowledge/<course>.yaml` (plain
YAML in the vault's git history); the package sample is the worked prototype.

## Staged integration

1. **Now.** `kb` package standalone; sample slice; validator; projection checked
   against `parse_course`. Harness code untouched.
2. **Next.** Put real maps in `<vault>/knowledge/`. Either `kb project` writes
   `<vault>/courses/<id>.yaml`, or `store/kb.py` loads the map directly and
   builds `Course`. One source of truth: the map.
3. **Then.** Tier-aware briefs: the writer is told which tier the learner is on
   and must stay inside that tier's `preserves`. Probes seed items and their
   verifier specs seed checks.
4. **Later.** Learner state gains a tier index per concept; the sequencing
   policy can decide descend / probe / ascend from the tier stack.

## Open questions

- Probes are free text in the prototype. Machine-checkable verifiers need their
  own schema (SymPy expression, script, rubric) before stage 3.
- Provenance (`gamma` from the vault note) has no field yet; add `sources` per
  claim when extraction starts writing maps.
- Whether `kb` stays a package inside this repo or becomes its own repo is a
  packaging question, not a modelling one; the dependency rule is the same.
