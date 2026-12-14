# Pilot 0 validation evidence

## Summary table

| Concept | Tiers | Cases | Probes | exact | sympy | numeric | choice | rubric | gamma |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| conditional-probability | 3 | 6 | 6 | 1 | 2 | 1 | 1 | 1 | 0.619 (13/21 grounded, 8 inferred) |
| independence | 2 | 4 | 4 | 0 | 1 | 0 | 1 | 2 | 0.625 (10/16 grounded, 6 inferred) |
| **total** | **5** | **10** | **10** | **1** | **3** | **1** | **2** | **3** | 23/37 grounded |

Both concepts clear the 0.6 gamma threshold under `--strict`. Accepted
`inferred` claims are the design decisions: notation `type` signatures, the
finite case tables, tier blocks, bridge choices and witness pairs. Every
grounded (`exact` or `fuzzy`) claim has a non-empty quote and a
`char_interval` checked against the deterministic extraction basis in
`pilot/tools/source_text.py`:

```python
"\n".join(page.extract_text() or "" for page in reader.pages)
```

The source yields 67 pages and 129,146 characters; all 23 grounded claim
quotes equal `text[start:end]` for their recorded intervals.

## Deliberate-lie test

On a temporary copy
(`/tmp/opencode/conditional-probability-slice-lie.yaml`), the tier-0
declaration was changed from `preserves: [cond]` / `omits: [of-b, joint, rev]`
to `preserves: [cond, joint]` / `omits: [of-b, rev]`, moving the
non-descending property `joint` into `preserves`.

Command:

```bash
uv run kb validate --strict /tmp/opencode/conditional-probability-slice-lie.yaml
```

Exit status: 1. Exact validator output:

```text
/tmp/opencode/conditional-probability-slice-lie.yaml: 1 problem(s)
  - conditional-probability.tier0: preserves 'joint' but it varies on block ['c1', 'c2', 'c3']
```
