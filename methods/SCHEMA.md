# Learning Method Spec Contract (`methods/*.yaml`)

Learning methods live as plain declarative YAML files in this top-level
directory — **outside** `.opencode/` and decoupled from agent skills.

## Required fields

```yaml
id: coarse-first            # slug matching filename (<id>.yaml)
version: 1                  # integer >= 1
summary: "..."              # 1-2 sentence description of the method
target_atomicity:           # non-empty subset of: [atomic, non_atomic]
  - non_atomic
steps:                      # ordered list of high-level phase identifiers
  - name: orient
    description: "..."
```

## Optional fields

- `inputs`: list of data dependencies the runner reads (e.g. `concept_graph`, `due_reviews`, `local_sources`).
- `outputs`: list of artifacts/events produced (e.g. `grade_event`, `review_state`).
- `defaults`: arbitrary key/value parameters read by the runner (e.g. `max_due_reviews: 3`).

## Tagging

When a session runs under a method, pass `--method <id>` and
`--domain-spec <domain_spec_id>` to `scripts/study_db.py event-add` so
`scripts/eval_telemetry.py` can measure retention outcomes per `(domain_spec_id, method_id)`.
