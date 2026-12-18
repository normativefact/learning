---
description: Grade the pending answer in the current session note
---

Run the `/grade` workflow in `AGENTS.md`.

Find the pending check/code item id (plus its canonical `<domain>:<slug>`
concept id, rung, and `presented:<ISO-8601>` timestamp if present) in the latest
session note (or use `$ARGUMENTS`). If I answered in chat rather than the note,
copy my chat answer into the note's answer marker first.

Log the learner's reply timestamp as `study_agent` before grading (Postgres
stamps `occurred_at = clock_timestamp()` and computes capped latency ≤ 30m or
flags `async_gap`; telemetry only, never penalizes relational grades):

```bash
uv run --project .. python ../scripts/study_db.py --role agent event-add attempt \
  --concept <domain:slug> --rung <k> --item <item-id> [--presented-at <ISO-8601>]
```

Launch `study-grader` with the item id, concept id, rung, answer context, and
the active `domain_spec_id` / `method_id` (from
`uv run --project .. python ../scripts/spec_registry.py resolve <domain>`, if
registered). `study-grader` reads the hidden key from Postgres
(`--role grader item-get <id> --with-key`, falling back to `.study/keys/<id>.md`
only for legacy pre-Postgres items) and logs the grade event to Postgres
(`--role grader event-add grade ...` with `--domain-spec` and `--method`). Never
call `--role grader` or read `.study/keys/` from the main agent.

After `study-grader` returns:
- Write feedback into the session note without revealing the reference solution
  as a colored callout: 🟢 `[!success]` for pass/correct (≥0.90), 🟠
  `[!warning]` for need-review/partial (0.50–0.89), 🔴 `[!danger]` for
  fail/not demonstrated (<0.50 or empty). Use the same color/emoji in chat.
- If concept/rung status or evidence changed, update Postgres with
  `uv run --project .. python ../scripts/study_db.py --role agent ...`.
- Sync background FSRS review state for non-atomic concepts:
  `uv run --project .. python ../scripts/fsrs_scheduler.py sync`.
- Refresh the read-only Obsidian views:
  `uv run --project .. python ../scripts/render_vault_views.py --out views`.
- Run `uv run --project .. python ../scripts/tidy_note.py <note-path>` so prior
  sections collapse and only the newest section stays open.

### Next-step transitions

- **If `refresher_needed` was returned** (forgotten or rusty prerequisite):
  log a `floor_flag` event via `study_db.py --role agent event-add floor_flag
  --concept <floor-id> --rung <k>` (and upsert a provisional `model_only`
  external node + atom-specific `requires` edge if missing). If it is a small
  slip, give a **quick 30–60s refresher** (5–8 lines max); if the prerequisite
  is genuinely rusty, run a **barebones interactive `drill-set`** (10–18
  micro-problems via `../scripts/render_drill.py` + `html_preview` →
  `html_render` in T3 Code) before continuing.
- **If the graded item was a `pre-check` (`math-atom-triad`):** never block or
  shame regardless of score or "I don't know". Immediately promote/present the
  atom's **advanced worked example** (`worked-example`) — staying strictly at
  this atom's zoom — followed by its fresh **post-question** (`check`), without
  re-testing the pre-question.
- **If the graded item was a `math-atom-triad` `check` (post-question) or
  `mix-check`:**
  - **Passed (`score > 0.75`):**
    1. Invoke **`study-flashcards`** with the atom's covered worked example /
       Rosetta Stone table / any delivered refreshers, plus canonical
       `concept_id` and `rung`. `study-flashcards` pipes clean `{front, back,
       prereq?}` JSON into `../scripts/publish_flashcards.py`, which lints,
       persists, routes `"prereq": true` cards to `Study::Prerequisites::math`
       and domain cards to `Study::<domain>`, and pushes to Anki in one shot
       (if AnkiConnect is offline, cards stay queued in Postgres and do not
       block study; flush later with
       `sync_anki.py push --domain <domain> --include-prereqs`).
    2. Choose next step:
       - If this completes a **pair of passed atoms** (atoms 2, 4, …) and no
         cumulative `mix-check` for this pair has been passed yet → create/
         present a cumulative **`mix-check`** requiring both/all prior atoms.
       - Else if **all** atoms in the territory are passed (`> 0.75`) → create/
         present the **integrated Tier 3 `capstone`** requiring the full chain.
       - Else → promote or create the **next atom's `pre-check`** and prefetch
         the following atom triad into `.study/queue/` in the background.
  - **Not passed (`score <= 0.75`):** address the gap first (quick refresher if
    a forgotten prereq, or targeted correction / fresh non-reskinned transfer
    check after repairing the misconception).
- **For `coarse-first` (non-math domains):** Priority is red > orange > pending
  > new material. If my answer says "I don't know" / "no clue" / nothing, do not
  immediately create another fine question: switch to an orientation or
  worked-example note at the same or coarser level, present it in chat, and
  stop. Otherwise promote a ready item from `.study/queue/` or generate the next
  step and prefetch the following territory.

Always enforce the **novelty rule** (reject any look-alike reskin that adds no
new operation/formula/concept). Keep the reply concise: no session recap or
summary of completed work.
