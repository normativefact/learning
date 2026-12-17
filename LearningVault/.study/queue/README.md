# Prefetch queue

Prefetched future items live here until the learner reaches them. Never show a
queued item in chat or in `sessions/` before it is promoted.

Each file is `<item-id>.md` with YAML frontmatter:

```yaml
---
id: orientation-t2-001
kind: orientation        # orientation | worked-example | check | code
territory: T2
status: ready            # only complete ready files are eligible
created_at: 2026-12-17 03:00
sources: ["sources/..."]
---
<item markdown>
```

Rules:

- The writer writes `.tmp-<id>.md` first and renames it when complete. Ignore
  leftover `.tmp-*` files; they are interrupted writes.
- Keys for prefetched `check`/`code` items live in Postgres `item_keys` (via
  `study-writer`); legacy pre-Postgres keys may live in `.study/keys/<id>.md`.
  The main agent must not read them.
- On `/learn` or `/grade`, reconcile before generating anything new:
  - skip/remove `.tmp-*`;
  - if an item id already appears in a session note, remove the duplicate queue
    copy;
  - promote a ready item only when it is the next needed step: append it to the
    session note first, then remove the queue file.
- Everything here is on disk so a PC shutdown does not lose state. An interrupted
  prefetch is simply retried the next time that territory is needed.
