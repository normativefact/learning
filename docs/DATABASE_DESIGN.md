# Knowledge database design

Status: schema v0 design. Companion to `docs/KNOWLEDGE_DB.md` (the seam in
prose) and `src/kb/` (prototype). "Now" means already implemented in `src/kb/`;
the rest is the plan.

## 1. Scope and boundaries

The database (`kb`) is the compiled, versioned, validated study map: what is
true about a subject, independent of any learner. The harness (`learnharness`)
owns everything that changes when a learner answers: stage, mastery, tier
index, activity choice, generated items, keys, attempts, notes, scheduling.

One-way dependency rule, enforced by `tests/test_kb.py`:

```
kb            pure data, validation, projection. Never imports learnharness.
learnharness  may read kb through one adapter module (store/kb.py).
              Nothing the harness writes mutates a map at runtime.
```

A stall ("keeps failing the tier-1 bridge") becomes an offline YAML edit
reviewed as a git diff, never a runtime write-back. Rule of thumb: identical
for every learner → `kb`; changes when a learner answers → `learnharness`.

## 2. Conceptual data model

```
KnowledgeMap ── ordered concepts ──> Concept
   │                                  ├── id, title, kind, summary
   │                                  ├── prereqs / unfolds_into (concept ids)
   │                                  ├── notation: [Notation]
   │                                  ├── cases {case_id: description}
   │                                  ├── properties: [Property] case -> exact value
   │                                  ├── tiers: [Tier] coarsest -> finest
   │                                  ├── question_types: [QuestionType]
   │                                  └── provenance: [Claim]
   └── sources: [Source] (registry; concepts reference ids)
```

| Object | Required | Meaning |
| --- | --- | --- |
| `KnowledgeMap` | `id`, `title`, `concepts`; `schema_version` once v0 ships | Unit of validation, projection and git review. |
| `Concept` | `id`, `title`, `kind`, `prereqs`, `summary`, `cases`, `properties`, `tiers` | Atomic teachable node. `kind` ∈ `fact/concept/procedure`, matching the harness enum. |
| `Notation` | `symbol`, `meaning` | Shared symbol entry. Optional `type` (e.g. `event pair -> [0,1]`). Same symbol across concepts must agree on `meaning` and `type`. |
| `Case` | id + one-line description | Instance in Ω_v; finite so tiers are mechanically checkable. |
| `Property` | `id`, `question`, `values` | Total function `case -> value`; exact quoted strings, type-strict equality. Optional `unit`, `answer_kind` (`numeric/string/bool/expression`). |
| `Tier` | `level`, `name`, `blocks`, `preserves`, `omits` | Partition of cases; levels contiguous `0..n-1`; each refines the previous; finest omits nothing. `preserves` is recomputed from blocks, not trusted. |
| `Bridge` | `property`, `witness: [x,y]` | Required on every non-finest tier: property fails here, descends next; pair in one block here, split next, with different values. |
| `Probe` | `id`, `prompt`, `verifier` | Tier seed question. Optional `case` (pin to a case), `properties` tested. |
| `Verifier` | `kind` + kind fields | `exact`, `sympy`, `numeric`, `choice`, `rubric`. No arbitrary `script` in v0. |
| `Source` | `id`, `citation` | Optional `url`, `edition`, `isbn`, `checksum`. Concept-level citation strings accepted as legacy. |
| `Claim` (provenance) | `claim`, `source` | `claim` is a dotted path in the concept (`summary`, `tiers.0.bridge`); optional `quote`, `char_interval: [a,b]`, `alignment`: `exact/fuzzy/inferred/ungrounded`. |
| `QuestionType` | `id`, optional `description` | Same shape as the harness type; passes through projection. |

Optional unless marked required: `notation`, `unfolds_into`, `question_types`,
`sources`, `provenance`, `probes`, notation `type`, property `unit`. Missing
notation or missing probes on a tier are warnings, not errors; published maps
should have at least one machine-verifiable probe per tier.

The file declares `preserves`/`omits` so intent is readable in a diff; the
validator recomputes both from `blocks` and the value table and rejects any
disagreement.

## 3. Storage layout

Default: one map per YAML document at `<vault>/knowledge/<map-id>.yaml`. If a
map exceeds ~200 concepts or ~1 MB, convert it (same schema) to a directory:

```
<vault>/knowledge/<map-id>/
    map.yaml              # schema_version, id, title, sources, concept_order
    concepts/<concept-id>.yaml
```

The loader accepts a file or a directory and returns the same `KnowledgeMap`.
Start single-file; do not split pre-emptively.

IDs are lowercase kebab-case (`^[a-z0-9]+(?:-[a-z0-9]+)*$`), globally stable.
Case ids and property ids are unique within a concept; probe ids unique within
a tier; `level` is an integer.

References: `prereqs`/`unfolds_into` use bare concept ids in the same map.
Qualified `other-map#concept-id` is reserved; a map using it must declare
`depends_on: [other-map]` and resolve from the same knowledge directory. v0
rejects qualified refs until the multi-map loader exists. `sources` are
map-local ids; a concept lists `sources: [id]`, with legacy strings kept
inline.

Why YAML: hand-reviewable text, clean git diffs, no build step, already used by
the prototype. Git history is the version store; there is no revision counter
in the file.

## 4. Schema v0, extended example

Extends the sample's `conditional-probability` concept with typed notation, a
structured probe + verifier, and claim-level provenance. The current sample
remains valid without these fields.

```yaml
schema_version: 0
id: conditional-probability-slice
title: Conditional probability and independence (compiled slice)

sources:
  - id: bh
    citation: "Blitzstein & Hwang, Introduction to Probability"
    edition: "2nd"

concepts:
  - id: conditional-probability
    title: Conditional probability
    kind: concept
    prereqs: []
    summary: "P(A | B) = P(A and B) / P(B) as restricting the sample space to B."
    sources: [bh]
    question_types:
      - {id: conditional-from-table, description: "Compute P(A|B) from joint and marginal probabilities."}
    notation:
      - {symbol: "P(A | B)", meaning: probability of A given B, type: "event pair -> [0,1]"}
    cases:
      c1: "P(B)=1/2, P(A∩B)=1/4, P(A)=1/2"
      c2: "P(B)=1/2, P(A∩B)=1/4, P(A)=1/4"
      c3: "P(B)=1/4, P(A∩B)=1/8, P(A)=1/2"
      # ... c4..c6 as in the sample
    properties:
      - id: cond
        question: "P(A | B)"
        answer_kind: numeric
        values: {c1: "1/2", c2: "1/2", c3: "1/2", c4: "1/4", c5: "1/4", c6: "1/3"}
      # ... of_b, joint, rev as in the sample
    tiers:
      - level: 0
        name: "Chance inside B"
        blocks:
          - [c1, c2, c3]
          - [c4, c5]
          - [c6]
        preserves: [cond]
        omits: [of_b, joint, rev]
        bridge:
          property: joint
          witness: [c1, c3]
        probes:
          - id: t0-meaning
            prompt: "In words, what does P(A | B) measure?"
            properties: [cond]
            verifier: {kind: rubric, criteria: ["Restricts the sample space to B", "Renormalises by P(B)"]}
          - id: t0-value
            prompt: "For P(B)=1/2 and P(A∩B)=1/4, compute P(A | B)."
            case: c1
            properties: [cond]
            verifier: {kind: sympy, expr: "1/2", answer_symbol: ans}
      - level: 1
        # blocks, preserves, omits, bridge as in the sample
        probes:
          - id: t1-multiplication
            prompt: "Compute P(A ∩ B) if P(A | B) = 2/3 and P(B) = 3/4."
            verifier: {kind: sympy, expr: "Rational(1, 2)", answer_symbol: ans}
    provenance:
      - claim: summary
        source: bh
        quote: "P(A|B) = P(A∩B)/P(B)"
        char_interval: [12040, 12062]
        alignment: exact
      - claim: tiers.0.bridge
        source: bh
        alignment: inferred
```

Verifier kinds:

- `exact`: `{kind, value}` — normalised string equality; cheapest.
- `sympy`: `{kind, expr, answer_symbol}` — parsed at validation; checked by
  `sympy.simplify(parsed_answer - parsed_expr) == 0`, same semantics as the
  harness `checking/symbolic.py`.
- `numeric`: `{kind, value, tolerance}` — tolerance required and positive.
- `choice`: `{kind, options, answer}` — answer must be in options.
- `rubric`: `{kind, criteria}` — grader-model checked, not mechanical; marked
  so in the view.
- A legacy bare string probe normalises to `Probe(prompt=s, verifier=None)`
  and is exempt from verifier checks. A case-pinned probe with an
  `exact`/`numeric` verifier is cross-checked against that case's property
  value.

## 5. Validation: mechanical vs editorial

Already mechanical in `src/kb/validate.py` (all kept): graph references and
acyclicity; duplicate ids; notation meaning agreement; nonempty cases; each
property total on cases (no missing/extra); nonempty tiers; contiguous levels;
blocks are a partition; refinement between tiers; recomputed preserves/omits
with type-strict equality; finest tier omits nothing; bridge rules including
distinct known witness in one block here, split next, separating the property.

New mechanical checks for v0:

- `schema_version` integer and supported; `kind` in the enum; kebab ids;
  unique case/property/probe/notation ids.
- Notation `type` optional string; symbol conflicts check `meaning` and `type`.
- Verifier shape per kind (required fields, no unknown fields, tolerance > 0,
  choice answer valid, sympy `expr` parses, rubric criteria nonempty, supported
  kind only).
- Probe `case` and `properties` exist; case-pinned exact/numeric verifier
  agrees with the property table.
- Provenance: `claim` path resolves in the concept, `source` resolves, valid
  `alignment`, `char_interval` non-negative with start < end, nonempty `quote`
  for exact/fuzzy; compute `gamma(concept) = grounded / total claims`.
- Warnings (fatal only under `--strict`): missing schema_version, no notation,
  tier without probes, `gamma` below threshold (default 0.6).

Editorial, permanently human-reviewed (or frontier-drafted then signed):
concept atomicity and `unfolds_into` splits; whether cases represent Ω_v and
property values are correct; whether the tier chain is pedagogically worth its
distinctions; bridge choice and probe ambiguity; whether a quote supports the
claim or is merely nearby. The validator proves tiers are consistent with the
table, not that the table is true; provenance makes the table reviewable.

## 6. The harness seam

**Stage 1 (now).** `kb.project.to_course_yaml(map)` emits the existing course
YAML (`id`, `title`, `topics[]` with `id`, `title`, `kind`, `prereqs`,
`summary`, `sources`); `learnharness.store.courses.parse_course` loads it
unchanged. `kb validate` runs first. No harness changes.

**Stage 2 (tier-aware read view).** Add `kb/view.py` (pure functions over
`KnowledgeMap`) and make `learnharness/store/kb.py` the only harness module
importing `kb`. `load_course(id, vault)` checks `<vault>/knowledge/` first,
then vault `courses/`, then packaged courses. One source of truth: the map.

```python
# kb/view.py
@dataclass(frozen=True)
class BridgeView:
    property_id: str
    question: str
    witness: tuple[CaseView, CaseView]   # id, description
    witness_values: tuple[str, str]

@dataclass(frozen=True)
class TierView:
    level: int
    name: str
    preserves: tuple[PropertyView, ...]   # id, question, values by case
    omits: tuple[PropertyView, ...]       # questions only for the writer
    bridge: BridgeView | None
    probes: tuple[ProbeView, ...]         # prompt only; verifier optional

@dataclass(frozen=True)
class ConceptView:
    id: str
    title: str
    kind: str
    prereqs: tuple[str, ...]
    summary: str
    notation: tuple[Notation, ...]
    tier: TierView | None
    question_types: tuple[QuestionTypeView, ...]

def course_view(m: KnowledgeMap) -> tuple[ConceptView, ...]
def concept_view(m: KnowledgeMap, concept_id: str, level: int | None = None) -> ConceptView
def writer_view(m: KnowledgeMap, concept_id: str, level: int) -> dict  # JSON-able brief input
def check_view(m: KnowledgeMap, concept_id: str, probe_id: str) -> ProbeView  # full verifier
```

At tier `k`, the writer brief gets: title, kind, prereqs, summary, notation,
that tier's `preserves` (questions and answers), `omits` (questions only),
bridge property with witness descriptions and differing values, and probe
prompts as seeds. What never crosses into writer-visible text: verifier
internals (`expr`, `answer`, rubric), other tiers' answers beyond
preserves/bridge, provenance alignment internals, and any learner field.
Verifiers cross only into the engine check path via `check_view`.

Ownership:

| Database (`kb`) | Harness (`learnharness`) |
| --- | --- |
| concept graph, prereqs, unfolds_into | stage, mode, mastery, fade level, per-concept tier index |
| notation, cases, properties, tiers, bridges, witnesses | activity kind, selection policy, item generation |
| probes, verifier specs, sources, provenance | attempts, grades, disputes, check execution |
| validation, projection, views | notes, schedule, LLM calls, state files |

Stall logs and revisions stay in the harness; a map edit they motivate is an
offline YAML change reviewed as a diff.

## 7. Authoring and compilation workflow

Weights versus sources (study-compiler §4.1): weights propose node names,
notation drafts and prose; sources ground notation, definitions, edge cases and
probe truth; `preserves`/`omits` and bridges are design decisions that must be
witnessed in the finite table, never taken on faith.

Multi-pass extraction, each pass a narrow schema with its own retry:

1. **f1 extract** from source chunks: candidate concepts, notation, definitions,
   citations with quotes/char intervals (local/mid model).
2. **f2 merge** across the map: dedupe, resolve prereqs/unfolds, flag cycles and
   non-atomic nodes (frontier review).
3. **f3 tiers** per concept: draft cases, property table, blocks, bridges,
   witnesses; the validator recomputes descent and witnesses and rejects false
   claims.
4. **f4 probes/verifiers**: write specs, execute against reference values,
   discard failures and regenerate only that probe.

At 25–100 concepts the agent-in-repo loop dominates: a coding agent edits YAML,
runs `kb validate`, and a human/second agent reviews `git diff`. Build the
validator, probe checks and provenance report before any ETL pipeline. All map
content is committed YAML; generated drafts are never silently accepted.

Provenance is per claim with a location and `alignment`; `gamma(concept)` is
the grounded fraction, printed by `kb validate --report`. `inferred` claims are
honest design decisions, not grounded text, and count against `gamma` so a
mostly-invented node is visible as a number.

## 8. Versioning and evolution

- `schema_version` is one integer at map top level. Missing defaults to `0`
  with a warning for legacy samples; new maps write it explicitly.
- Loader accepts versions `<= CURRENT`; newer files fail with a clear "upgrade
  kb" message, never partial parsing.
- Within a version only additive optional fields are allowed. Required-field
  changes, renames or semantic changes bump the version and ship a migration
  in `kb/migrate.py` (`kb migrate PATH --to N` writes a new file, does not edit
  in place by default). Migrations are chained pure dict transforms with
  fixture tests per version.
- Stage-1 projection stays on the existing course YAML shape regardless of
  schema additions; unrelated new fields do not leak into projected courses.
- Concept ids are permanent; a rename adds `aliases: [old-id]` so old harness
  records can map once (or is handled by a harness-side migration).

## 9. Scale and queries

At 25 concepts, load the whole map per call; YAML parse plus validation is
milliseconds. Keep the in-memory `KnowledgeMap`; build lightweight indexes
lazily for directory maps: `concepts: dict[id, Concept]` in file/order,
reverse prerequisite adjacency, `symbol -> [(concept_id, meaning, type)]`, and
`property_id` lookup per concept.

Queries needed:

- Validator: all concepts/tiers, property tables, symbol index, graph
  adjacency — linear in cases × properties × tiers.
- Harness sequencing: prerequisite closure, topic order, `is_unlocked`,
  `ancestors(topic)`.
- Briefing: one `ConceptView(concept_id, tier)`; one `ProbeView(probe_id)`.
- CLI: `kb validate`, `kb show MAP CONCEPT [--tier k]`, `kb report`,
  `kb project`.

For thousands of concepts: directory-per-map lazy loading, in-memory indexes
per load, and a process cache in `learnharness/store/kb.py` keyed by realpath +
mtime. No SQLite or service. If a real index is ever needed, generate a cache
with `kb index` and never treat it as source of truth.

## 10. Gap list (next small concrete tasks)

1. **Schema version + strict validate**: `schema_version`, map `sources`
   registry, `question_types`, notation `type`, warnings and `--strict`, tests
   per shape error.
2. **Structured probes/verifiers**: `Probe`/`Verifier` in `model.py`, parse
   string and object forms in `load.py`, validate shape + sympy parse +
   case-value agreement.
3. **Provenance + gamma**: `Source`/`Claim` in model/load, validate paths and
   alignments, compute `gamma(concept)`, print in `kb validate --report`.
4. **`kb show` / `kb report`**: concept at a tier and map counts, for authoring
   and diff review.
5. **Tier-aware view (`kb/view.py`)**: `ConceptView`, `TierView`, `BridgeView`,
   `ProbeView`, `writer_view`, `check_view`; tests that verifier answers stay
   out of `writer_view`.
6. **Harness adapter (`learnharness/store/kb.py`)**: one-way import of `kb`;
   lookup `<vault>/knowledge/` → `<vault>/courses/` → packaged; convert views
   into existing `Course`/`Topic`; no pedagogy or engine changes.
7. **Tier-aware brief wiring**: add tier blocks/omits/bridge and probe seeds to
   brief input; keep verifiers out of agent-visible prompts; mock writer test.
8. **Directory map loader**: accept `knowledge/<map-id>/map.yaml` +
   `concepts/*.yaml`; assert identical model to single-file; mtime cache.
9. **Published map in vault**: real `<vault>/knowledge/` probability map;
   `kb project` in CI.
10. **Cross-map imports** when needed: `depends_on` + qualified ids, validate
    over the resolved closure. Learner state stays in the harness.
