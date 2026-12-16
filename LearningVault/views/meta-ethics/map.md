<!-- GENERATED FROM POSTGRES (study_dev) — DO NOT EDIT BY HAND. Refresh via `uv run python scripts/render_vault_views.py`. -->

# meta-ethics — Knowledge Map

← [[views/index|All domains]] · [[views/meta-ethics/progress|Progress]]

## Goal: Understand meta-ethics — status, meaning, and justification of moral claims (`meta-ethics:goal`)

- **Status:** `source_grounded` · **Kind:** `goal`

## Territory Graph

```mermaid
flowchart TD
    n_meta_ethics_t1_field_frame["Field frame — what meta-ethics asks and the questions it separates"]
    n_meta_ethics_t2_realism_axis["Realism axis — stance-independent moral facts and what kind"]
    n_meta_ethics_t3_cognitivism_axis["Cognitivism axis — moral beliefs vs non-cognitive attitudes"]
    n_meta_ethics_t4_arguments_evidence["Arguments and evidence — core arguments, epistemology, skepticism"]
    n_meta_ethics_t2_realism_axis -.->|contrasts| n_meta_ethics_t3_cognitivism_axis
    n_meta_ethics_t2_realism_axis -->|requires R0→R1| n_meta_ethics_t1_field_frame
    n_meta_ethics_t3_cognitivism_axis -->|requires R0→R1| n_meta_ethics_t1_field_frame
    n_meta_ethics_t4_arguments_evidence -->|requires R0→R1| n_meta_ethics_t2_realism_axis
    n_meta_ethics_t4_arguments_evidence -->|requires R0→R1| n_meta_ethics_t3_cognitivism_axis
```

## Territories

### Field frame — what meta-ethics asks and the questions it separates (`meta-ethics:t1-field-frame`)

- **Status:** `validated` · **Kind:** `territory` · **Zoom:** `1`
- **R0 gist** (`validated`): Meta-ethics asks about the status, meaning, and justification of moral thought and talk rather than what is right or wrong.
- **Zoom-in subconcepts:**
  - `meta-ethics:z2-four-question-grid` **four-question grid — semantic, metaphysical, epistemological, psychological** (`placeholder`, `model_only`)
  - `meta-ethics:z2-normative-meta-applied` **normative / meta / applied ethics distinction** (`placeholder`, `model_only`)

> [!quote]- Sources & Evidence
> - [[sources/philosophy/sep-metaethics#1. General Observations|sep-metaethics §1 L9-19]] (`local_source`, exact)
> - [[sources/philosophy/sep-metaethics#5. Moral Epistemology|sep-metaethics §5-6 L79-121]] (`local_source`, exact)
> - [[sources/philosophy/sep-moral-realism#3. Metaphysics|sep-moral-realism §3-6 L53-151]] (`local_source`, exact)
> - `check-t1-001 (score 1.00, 2026-12-15)` (`learner`, exact)

### Realism axis — stance-independent moral facts and what kind (`meta-ethics:t2-realism-axis`)

- **Status:** `validated` · **Kind:** `territory` · **Zoom:** `1`
- **R0 gist** (`validated`): Positions differ over whether there are stance-independent moral facts and what sort of thing they are.
- **Prerequisite floors:** `meta-ethics:t1-field-frame` (Field frame — what meta-ethics asks and the questions it separates) @ R1 (for R0+)
- **Relations:** `contrasts` → `meta-ethics:t3-cognitivism-axis`, `related` → `meta-ethics:t3-cognitivism-axis`
- **Zoom-in subconcepts:**
  - `meta-ethics:z2-analytic-vs-synthetic` **analytic vs synthetic naturalism** (`placeholder`, `model_only`)
  - `meta-ethics:z2-constructivism` **constructivism** (`placeholder`, `model_only`)
  - `meta-ethics:z2-error-theory` **error theory** (`placeholder`, `model_only`)
  - `meta-ethics:z2-intuitionism` **intuitionism** (`placeholder`, `model_only`)
  - `meta-ethics:z2-naturalism-muddle` **naturalism definitional muddle** (`placeholder`, `model_only`)
  - `meta-ethics:z2-relativism` **relativism** (`placeholder`, `disputed`)

> [!quote]- Sources & Evidence
> - [[sources/philosophy/sep-metaethics#3. Naturalism and Non-naturalism|sep-metaethics §3 L33-45]] (`local_source`, exact)
> - [[sources/philosophy/sep-moral-realism#3. Metaphysics|sep-moral-realism §3 L53-87]] (`local_source`, exact)
> - [[sources/philosophy/sep-moral-realism#6. Semantics|sep-moral-realism §6 L129-153]] (`local_source`, exact)
> - [[sources/philosophy/sep-naturalism-moral#1. What is Moral Naturalism?|sep-naturalism-moral §1 L9-57]] (`local_source`, exact)
> - [[sources/philosophy/sep-moral-non-naturalism#1. The Naturalistic Fallacy|sep-moral-non-naturalism §1-3 L9-47]] (`local_source`, exact)
> - [[sources/philosophy/sep-skepticism-moral#1. Varieties of Moral Skepticism|sep-skepticism-moral §1 L9-93]] (`local_source`, exact)
> - `q-6b2e9f41 (score 1.00, 2026-12-16)` (`learner`, exact)

### Cognitivism axis — moral beliefs vs non-cognitive attitudes (`meta-ethics:t3-cognitivism-axis`)

- **Status:** `validated` · **Kind:** `territory` · **Zoom:** `1`
- **R0 gist** (`validated`): Cognitivism says moral claims express truth-apt beliefs; non-cognitivism says they express non-cognitive attitudes or commitments.
- **Prerequisite floors:** `meta-ethics:t1-field-frame` (Field frame — what meta-ethics asks and the questions it separates) @ R1 (for R0+)
- **Zoom-in subconcepts:**
  - `meta-ethics:z2-emotivism` **emotivism** (`placeholder`, `model_only`)
  - `meta-ethics:z2-expressivism-quasi-realism` **expressivism / quasi-realism** (`placeholder`, `model_only`)
  - `meta-ethics:z2-hybrid-theories` **hybrid theories** (`placeholder`, `model_only`)
  - `meta-ethics:z2-internalism-externalism` **internalism / externalism about motivation** (`placeholder`, `model_only`)
  - `meta-ethics:z2-prescriptivism` **prescriptivism** (`placeholder`, `model_only`)
  - `meta-ethics:z2-sem-vs-psych-noncognitivism` **semantic vs psychological non-cognitivism** (`placeholder`, `model_only`)

> [!quote]- Sources & Evidence
> - [[sources/philosophy/sep-metaethics#4. Is/Ought and the Open Question Argument|sep-metaethics §4 L47-77]] (`local_source`, exact)
> - [[sources/philosophy/sep-moral-cognitivism#1. A More Detailed General Description|sep-moral-cognitivism §1 L9-27]] (`local_source`, exact)
> - [[sources/philosophy/sep-moral-cognitivism#2. Principal Varieties in More Detail|sep-moral-cognitivism §2 L29-95]] (`local_source`, exact)
> - [[sources/philosophy/sep-moral-cognitivism#3. Motivations for Non-cognitivism|sep-moral-cognitivism §3 L97-163]] (`local_source`, exact)
> - [[sources/philosophy/sep-moral-realism#4. Psychology|sep-moral-realism §4 L89-105]] (`local_source`, exact)
> - `q-8f3d2a7c (score 0.95, 2026-12-16)` (`learner`, exact)

### Arguments and evidence — core arguments, epistemology, skepticism (`meta-ethics:t4-arguments-evidence`)

- **Status:** `source_grounded` · **Kind:** `territory` · **Zoom:** `1`
- **R0 gist** (`source_grounded`): A core set of arguments tests positions on meaning, existence, knowledge, and motivation.
- **Prerequisite floors:** `meta-ethics:t2-realism-axis` (Realism axis — stance-independent moral facts and what kind) @ R1 (for R0+), `meta-ethics:t3-cognitivism-axis` (Cognitivism axis — moral beliefs vs non-cognitive attitudes) @ R1 (for R0+)
- **Zoom-in subconcepts:**
  - `meta-ethics:z2-debunking` **debunking arguments** (`placeholder`, `model_only`)
  - `meta-ethics:z2-disagreement` **argument from disagreement** (`placeholder`, `model_only`)
  - `meta-ethics:z2-is-ought` **is/ought gap** (`placeholder`, `model_only`)
  - `meta-ethics:z2-naturalistic-fallacy` **naturalistic fallacy** (`placeholder`, `model_only`)
  - `meta-ethics:z2-open-question` **open question argument** (`placeholder`, `model_only`)
  - `meta-ethics:z2-skeptical-regress` **skeptical regress and moral skepticism** (`placeholder`, `model_only`)

> [!quote]- Sources & Evidence
> - [[sources/philosophy/sep-metaethics#4. Is/Ought and the Open Question Argument|sep-metaethics §4 L47-77]] (`local_source`, exact)
> - [[sources/philosophy/sep-metaethics#5. Moral Epistemology|sep-metaethics §5 L79-103]] (`local_source`, exact)
> - [[sources/philosophy/sep-moral-non-naturalism#1. The Naturalistic Fallacy|sep-moral-non-naturalism §1-2 L9-33]] (`local_source`, exact)
> - [[sources/philosophy/sep-naturalism-moral#4.1 The Open Question Argument|sep-naturalism-moral §4.1 L169-183]] (`local_source`, exact)
> - [[sources/philosophy/sep-moral-realism#1. Moral Disagreement|sep-moral-realism §1 L9-33]] (`local_source`, exact)
> - [[sources/philosophy/sep-moral-realism#2. Explanation|sep-moral-realism §2 L35-51]] (`local_source`, exact)
> - [[sources/philosophy/sep-moral-realism#5. Epistemology|sep-moral-realism §5 L107-127]] (`local_source`, exact)
> - [[sources/philosophy/sep-skepticism-moral#3. Arguments for Moral Skepticism|sep-skepticism-moral §3 L107-251]] (`local_source`, exact)
> - [[sources/philosophy/sep-moral-epistemology#1. Sociological: Moral Disagreement and Social Diversity|sep-moral-epistemology §1-4 L9-155]] (`local_source`, exact)
> - [[sessions/2026-12-15-metaethics|2026-12-15-metaethics · q-4e8b2a6f]] [R2] (`learner`, inferred) — T4 check score 0.80 (partial/orange): is/ought gap, open question argument, and skepticism labels solid; disagreement limit reversed; debunking target/limit wrong; skeptical regress blank ('no idea'). Needs worked-example re-teach on disagreement limit, debunking, skeptical regress before re-check.

## Open Gaps & Disputes

> [!warning]- Recorded gaps
> - `meta-ethics:goal` (gap): Treat relativism as a map-level placement; do not build a deep unit unless the learner asks. (`meta-ethics/map.yaml#gap-relativism-thin`)
> - `meta-ethics:goal` (gap): State the stipulation being used whenever a term is mapped. (`meta-ethics/map.yaml#gap-contested-boundary-terms`)
> - `meta-ethics:goal` (gap): Sources present burdens and replies; they do not settle which substantive position is true. Do not require the learner to defend a winner. ([[sources/philosophy/sep-moral-realism#1. Moral Disagreement|sep-moral-realism §1 L9-33]])

