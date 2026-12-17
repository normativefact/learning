# Goal: 2D-to-3D roof measurement — from photographs to metric roof takeoffs

Status: confirmed 2026-12-17 (overview confirmed in chat; no familiarity marks; strict Tier 3 default; local references not requested yet)
Created: 2026-12-17
Source: learner-provided syllabus briefing saved at `sources/roof-measurement/syllabus.md`
Domain: `roof-measurement`
Depth target: Tier 3 — Applied Engineering & Algorithms (entire syllabus)

## Why

I want to understand how exterior-roof measurement systems turn photos into
trustworthy metric roof models and contractor-grade takeoffs. I want to reason
about the whole pipeline at Tier 3 engineering depth: how a camera projects a
house into pixels, how multi-view geometry and bundle adjustment recover rigid
3D structure, how segmentation and planar fitting turn a noisy scan into roof
"origami", and how areas, pitch, linear takeoffs, waste, and error bounds are
computed—plus why single-photo measurement hits hard information-theoretic
limits.

## Done when

- [ ] I can explain camera/single-view geometry (pinhole projection, calibration
      and undistortion, vanishing points/horizons, planar homography) and why a
      single photo has unidentifiable metric scale without an anchor.
- [ ] I can trace multi-view reconstruction from feature matching → epipolar
      geometry/pose recovery → triangulation → Structure-from-Motion, and name
      its failure modes (textureless/glossy roofs, repeated shingles, outliers).
- [ ] I can explain global optimization and dense reconstruction: bundle
      adjustment, MVS, VIO/sensor fusion, neural fields, and how metric scale
      gets locked (GPS/RTK/IMU/LiDAR/known dimensions).
- [ ] I can design the semantic + planar roof-fitting stage: segmentation,
      3D plane extraction, plane-plane intersections for ridges/valleys/rakes/
      eaves, watertight roof topology/wireframe, and architectural constraints.
- [ ] I can compute and critique metric takeoffs: sloped area/squares, per-facet
      pitch, linear edge types, waste factor, and uncertainty propagation /
      confidence bounds on occluded regions.
- [ ] I can compare capture strategies (multi-angle aerial, ground multi-view,
      single-view heuristic), distinguish solved / hard-frontier / fundamentally
      unsolvable cases, and sketch a defensible Tier 3 pipeline for a multi-pitch,
      partially occluded house like the example.

## Cutoff

Once every done-when item is demonstrated at Tier 3 across all six syllabus
modules (with Tier 1/Tier 2 as orientation and Tier 4 used only as reference),
stop assigning new roof-measurement material. Keep reviews active-only.

## Constraints

- Scope: the entire syllabus — all six modules plus the customer requirements,
  capture strategies, and limitations context.
- Depth: Tier 3 (Applied Engineering & Algorithms) as the target for every
  territory, climbed explicitly **Tier 1 → Tier 2 → Tier 3** per territory so
  the conceptual base is solid before engineering detail; Tier 4 is
  just-in-time reference unless asked for.
- Use only the sections needed for the goal; one concrete next action at a time.
- Deliver checks directly in T3 Code chat (the learner is fine answering here;
  T3 Code renders LaTeX). Mirror them into session notes for durable memory.
- The local source is a learner-provided briefing without citations; label
  claims beyond it as `model`/`inferred`, and do not pretend the two referenced
  photographs are available in the vault.
- The overview, plan, and map are provisional and revised when evidence changes.
- Meta-ethics is paused (archived at `.study/archive/2026-12-17-meta-ethics/`)
  and will be resumed soon; do not assign meta-ethics work meanwhile.

## Out of scope

- Tier 4 proofs/derivations (projective-space theory, Lie-group derivations,
  full covariance derivations) unless a Tier 3 algorithm needs them or I ask.
- Implementing photorealistic material-swap/rendering or catalog SKU embedding.
- Vendor internals, pricing/sales playbooks, legal/warranty/material-order
  certification, and full production reconstruction deployments.
- Treating the two single-viewpoint images as measurable stereo evidence.
