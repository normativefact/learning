<!-- GENERATED FROM POSTGRES (study_dev) — DO NOT EDIT BY HAND. Refresh via `uv run python scripts/render_vault_views.py`. -->

# roof-measurement — Study Progress

← [[views/index|All domains]] · [[views/roof-measurement/map|Knowledge Map]]

**Totals:** 1 events (1 grades: 🟢 0 · 🟠 1 · 🔴 0)

| Time | Type | Band | Concept | Rung | Item | Score | Verdict | Note |
|---|---|---|---|---|---|---|---|---|
| 2026-12-16 22:34 | `grade` | 🟠 | `roof-measurement:t1-camera-single-view` | R1 | `q-3f8a2c1d` | 0.55 | partial | Right: coplanar wall features can inherit the garage door scale, off-plane roof facets cannot, raw pixel area underestimates sloped area due to viewing-angle compression, the recessed door mis-scales the front facade while still scaling its own plane, and the hidden rear roof is unrecoverable from one view even with a perfect ruler. Wrong or missing: A omits the hard-occlusion/visibility limit on the visible roof and the single-view depth/orientation reason; B contradicts itself on steep-vs-shallow foreshortening, places the larger underestimate on the shallow porch, and omits the per-facet pitch/orientation or extra-view/depth information required for true sloped area. Next correction: for each roof facet, determine its tilt relative to the camera view plane before comparing projected pixel area, and state separately the geometric scale ambiguity and the physical occlusion limit. |

