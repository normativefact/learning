# Domain Spec Contract (`domain_specs/*.yaml`)

Domain specs configure per-domain study defaults as plain YAML in this
top-level directory — **outside** `.opencode/`.

## Required fields

```yaml
id: meta-ethics             # slug matching filename (<id>.yaml)
domain: meta-ethics         # must match concepts.domain in Postgres
title: Meta-Ethics
default_method: coarse-first  # must match a file in methods/<id>.yaml
anki_opt_in: false          # whether atomic items in this domain sync to Anki
target_rungs: [0, 1, 2, 3, 4]  # non-empty list of integers in 0..4
verifier_preference:        # non-empty subset of item_keys.verifier_kind
  - rubric
```

## Optional fields

- `notes`: short free-text rationale (e.g. why a method or Anki setting was chosen).
- `method_overrides`: optional map of per-domain parameter overrides passed to the method.

Updates to `default_method` after reviewing `scripts/eval_telemetry.py` reports
are committed as normal git diffs.
