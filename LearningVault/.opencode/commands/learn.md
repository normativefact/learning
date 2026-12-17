---
description: Start or continue a study session from the goal
---

Run the `/learn` workflow in `AGENTS.md`.

Chat is the interface; PostgreSQL (`study_dev`) is durable memory; Obsidian
`views/` is a read-only rendered view. Read `.study/goal.md`, `.study/source.md`,
`.study/overview.md`, `.study/plan.md`, and `.study/queue/`, and query Postgres
as `study_agent`:

```bash
uv run --project .. python ../scripts/spec_registry.py resolve <domain>
uv run --project .. python ../scripts/study_db.py --role agent concept-list --domain <domain>
uv run --project .. python ../scripts/study_db.py --role agent event-list --limit 20
uv run --project .. python ../scripts/study_db.py --role agent due-reviews --domain <domain> --limit 3
```

Start your reply with a one-line goal/cutoff reminder and put the actual
substance in chat.

- If the goal is missing or vague, clarify it conversationally in chat before
  planning.
- If `.study/overview.md` is missing or the goal changed, use `study-scout` and
  `study-planner` to create it plus `.study/plan.md`, persist the concepts
  (`<domain>:<slug>`), rungs, edges (`requires` with `--from-rung` & `--to-rung`),
  and evidence to Postgres via `study_db.py --role agent`, refresh `views/` via
  `uv run --project .. python ../scripts/render_vault_views.py --out views`, then
  **present the compact overview directly in chat** (not just a file path) and
  ask confirm/correct in chat. Stop only for that confirmation.
- Once the overview is confirmed:
  - Check `due-reviews` first (after unresolved red/orange items — never count
    a cold `pre-check` as a blocking failure): if any `active` relational
    `(concept_id, rung)` is overdue, surface a short top-down synthesis check
    (prediction + reasoning, edge-case solving, contrasting comparison, or
    symbolic/numeric transfer — **never** a re-read or passive recall) for the
    top due item before introducing a brand-new territory/atom.
  - Check prerequisite floors for the next territory/atom first:
    `uv run --project .. python ../scripts/study_db.py --role agent prereq-floor <concept-id> --rung <k>`.
    If an already-learned prerequisite was forgotten, give a **quick refresher**
    (30–60s, 5–8 lines max via `study-writer` kind `refresher` or inline) right
    before continuing — never derail into a full lecture.
  - Recover from `.study/queue/` first (ignoring `.tmp-*` and duplicates).
  - **If active `method_id == math-atom-triad` (all math & mathy-physics domains):**
    - Work **atom by atom** within the current territory:
      1. **Pre-question (`pre-check`):** present cold first (placement; never
         blocks or shames). Stamp `presented:<ISO-8601>` from `date -Iseconds`.
      2. **Advanced worked example (`worked-example`):** after the pre-question
         attempt (even "I don't know"), present the high-information step-by-step
         worked example (derivations, worked numbers/symbols, assumptions,
         units, sanity checks, edge cases, traps, "why this step", "what would
         change if…"; no hidden graded question).
      3. **Post-question (`check`):** present a fresh transfer check requiring
         real math/symbolic work (must pass the **novelty rule**: at least one
         operation/formula/concept not in any prior check; reject look-alike
         reskins). `study-writer` also extracts every new formula/symbol/label
         into separate **atomic Anki cards** (`--atomicity atomic
         --anki-eligible`).
    - After each pair of passed atoms (`> 0.75`), present a cumulative **mixed
      question (`mix-check`)** requiring both (and accumulating across the
      territory).
    - Only after **all** atoms in the territory pass (`> 0.75`), run the
      **integrated Tier 3 capstone (`capstone`)** requiring the full chain.
    - Prefetch the next atom triad (`pre-check`, `worked-example`, `check` +
      atomic Anki cards) into `.study/queue/` in the background; never show
      queued material yet.
  - **If active `method_id == coarse-first` (non-math conceptual domains):**
    - If not queued, open the current territory with **orientation + first check
      together** (via `study-writer`, passing canonical `<domain>:<slug>` and
      target rung), write both into the session note (stamping
      `presented:<ISO-8601>` from `date -Iseconds` in the `<!-- item:... -->`
      comment), and present both in chat. Do not wait for "tell me when you're
      ready." Prefetch the next territory pair into `.study/queue/`.
- If the learner answers in chat, copy the answer into the session note before
  grading. If they say "I don't know"/"no clue" on a `pre-check`, move straight
  to the atom's advanced worked example; on a regular `check`, switch to a
  quick refresher, orientation, or worked example — never another fine question.
- After every session-note write/append/promotion, run
  `uv run --project .. python ../scripts/tidy_note.py <note-path>` so prior
  sections collapse and only the newest section stays open.
- Use status colors in chat/note: 🟢 `[!success]` pass, 🟠 `[!warning]` need
  review, 🔴 `[!danger]` fail/not demonstrated; prioritize red > orange >
  pending > new material (excluding cold `pre-check` placement attempts).
- Keep the chat conversational and brief: no summary of what the learner has
  done, no recap/status report, no bullet-point wrap-up. Just present what is
  needed now (the next explanation/question) and let the conversation flow.
- End with one clear action.
