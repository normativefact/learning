---
description: Grade the pending answer in the current session note
---

Run the `/grade` workflow in `AGENTS.md`.

Find the pending check/code item id (plus its canonical `<domain>:<slug>`
concept id and rung) in the latest session note (or use `$ARGUMENTS`). If I
answered in chat rather than the note, copy my chat answer into the note's
answer marker first.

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

Priority for next action: red > orange > pending > new material. If my answer
says "I don't know" / "no clue" / nothing, do not immediately create another
fine question: switch to an orientation or worked-example note at the same or
coarser level, present it in chat, and stop.

If a ready next item is in `.study/queue/`, promote it into the session note and
present it directly in chat. Otherwise generate the next step and kick off a
background prefetch of the following territory. Keep the reply concise: no
session recap or summary of completed work.
