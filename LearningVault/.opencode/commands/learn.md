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
  - Check `due-reviews` first (after unresolved red/orange items): if any
    `active` relational `(concept_id, rung)` is overdue, surface a short
    top-down synthesis check (prediction + reasoning, edge-case solving, or
    contrasting comparison — **never** a re-read or passive recall) for the top
    due item before introducing a brand-new territory.
  - Check prerequisite floors for the next territory first:
    `uv run --project .. python ../scripts/study_db.py --role agent prereq-floor <concept-id> --rung <k>`.
    If an external or unvalidated floor blocks entry, address or confirm it
    before fine checks.
  - Recover from `.study/queue/` first. If the next step is not queued, open the
    current territory with **orientation + first check together** (via
    `study-writer`, passing canonical `<domain>:<slug>` and target rung), write
    both into the session note, and present both in chat. Do not wait for
    "tell me when you're ready."
- After presenting the current step, start a background prefetch of the next
  territory's orientation + first check into `.study/queue/`; never show queued
  material yet.
- If the learner answers in chat, copy the answer into the session note before
  grading. If they say "I don't know"/"no clue", switch to orientation/worked
  example; do not generate another fine question.
- After every session-note write/append/promotion, run
  `uv run --project .. python ../scripts/tidy_note.py <note-path>` so prior
  sections collapse and only the newest section stays open.
- Use status colors in chat/note: 🟢 `[!success]` pass, 🟠 `[!warning]` need
  review, 🔴 `[!danger]` fail/not demonstrated; prioritize red > orange >
  pending > new material.
- Keep the chat conversational and brief: no summary of what the learner has
  done, no recap/status report, no bullet-point wrap-up. Just present what is
  needed now (the next explanation/question) and let the conversation flow.
- End with one clear action.
