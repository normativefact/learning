# Source notes — roof-measurement goal

## Primary source

| Local file | What it is | Use for this goal |
| --- | --- | --- |
| `sources/roof-measurement/syllabus.md` | Learner-provided briefing pasted into chat on 2026-12-17; saved locally with provenance header. | The organizing map for all six modules (Tier 1–4 columns), customer requirements, capture strategies, the 6-stage pipeline, the coarse mental model, and the solved/hard/unsolvable limitations. |
| `sources/roof-measurement/online-resources.md` | Curated online resource index compiled 2026-12-17 by a research subagent (30 sources across T1–T5 + cross-cutting; URLs verified where possible; full texts not mirrored locally). | External grounding beyond the briefing: textbook/course/paper/doc links for each module; cite by resource title/URL and mark as web-derived/unverified full text where relevant. |

## Provenance and honesty

- The briefing is a `syllabus` source: it names topics and Tier 3 algorithms
  (e.g., Zhang calibration, LSD, SIFT/SuperPoint+LightGlue, RANSAC, 5/8-point
  algorithms, COLMAP, Ceres, MVS, VIO, Mask2Former/SAM, RANSAC/PCA plane fit,
  PolyFit/ILP, CAD→BOM) but gives no derivations, citations, or vendor methods.
- The two reference roof photographs are **not** stored in this vault. Treat
  statements about them as the briefing's framing, not measured evidence.
- Numbers in the briefing (aerial ~1–2% area error, ground ~2–5%, single-view
  10–30%+, 0.75 in edge tolerance, 8–10% vs 15–18% waste, 60–75% hidden roof)
  are recorded as claims from the briefing, not independently verified.
- For Tier 3 explanations that go beyond the briefing's one-liners, mark the
  claim `model` or `inferred` in notes/map evidence, or add a local reference
  under `sources/` with provenance. Never invent a quote, heading, or citation.

- Online resource summaries/verification in `online-resources.md` are web-derived
  and their full texts are not mirrored locally; cite the resource title/URL,
  and do not quote exact wording as if from a local source unless the text is
  actually added under `sources/`. Vendor claims (EagleView/Hover) are
  vendor-reported, not independently validated.

## Citation rule

Cite a local file and heading or line range, e.g.
`sources/roof-measurement/syllabus.md §3` or
`sources/roof-measurement/syllabus.md #The 6-Stage Measurement Pipeline`.
In session notes use collapsed Obsidian heading wikilinks such as
`[[sources/roof-measurement/syllabus#3. The 2D-to-3D Problem: Coarse Picture & Progressive Syllabus|Syllabus §3]]`.
Never invent a page number, quote, or section.
