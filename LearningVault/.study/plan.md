# Study Plan — 2D-to-3D Roof Measurement (`math-atom-triad`)

Status: active (confirmed 2026-12-17; regrouped into 5 territories / 22 atoms)
Created: 2026-12-17
Goal: `.study/goal.md`
Overview: `.study/overview.md`
Domain spec: `domain_specs/roof-measurement.yaml` (`method: math-atom-triad`, `anki_opt_in: true`)
Source map: `.study/source.md`

**Current slice:** Stage 1 — **T1 Single-View Projective Geometry & Monocular
Limits**, starting at **T1 A1 (Pinhole projection, $SE(3)$, back-projected rays
& scale invariance)** under `math-atom-triad`.
- Prior conceptual check `q-3f8a2c1d` (T1 R1) established coarse Stage-1
  baseline; old reskinned Tier 3 check `q-7e037691` is retired/superseded by
  the atomized T1 A1–A5 progression (do **not** reuse `q-7e037691`).
- Prior stale T2 prefetch files in `.study/queue/` (`orientation-t2-001.md`,
  `q-9c4e7a2f.md`) are obsolete under the regrouped 5-territory / 22-atom map
  and should be replaced with fresh T1 A2 triad prefetch once T1 A1 opens.
- **Physics correction recorded:** The earlier `q-3f8a2c1d` foreshortening
  feedback had front-elevation vs. nadir geometry inverted. For a horizontal
  front camera ($\mathbf{v}$ horizontal) looking at front-facing roof slopes, a
  shallow $4/12$ porch has $|\mathbf{n}\cdot\mathbf{v}| = \sin 18.4^\circ \approx 0.32$,
  which is compressed *more* than a steeper $10/12$ front-facing slope
  ($\sin 39.8^\circ \approx 0.64$); from a top-down nadir camera ($\mathbf{v}$
  vertical), the steeper slope is compressed more ($\cos\theta$). The earlier
  bogus "foreshortening misconception" flag has been removed; T1 A5 will work
  both views explicitly in vectors.

**Method contract (`math-atom-triad`):**
- Every atom runs: optional **quick refresher** (30–60s, 5–8 lines max if a
  prerequisite was forgotten) → **pre-question** (`pre-check`, cold placement;
  never blocks/shames, excluded from FSRS penalties) → **advanced worked
  example** (`worked-example`, full numbers/symbols, coordinate frames & sign
  checks, derivations/"why this step", assumptions, units, sanity checks, traps,
  "what would change if…"; no hidden graded question) → **post-question**
  (`check`, fresh math/symbolic transfer requiring at least one novel
  operation/formula/concept not in any prior check).
- **Mandatory Anki:** `study-writer` extracts every new formula, symbol
  definition, and arbitrary label per atom as `--atomicity atomic
  --anki-eligible --kind flashcard`, and the parent runs
  `sync_anki.py push --domain roof-measurement` after atom completion or batch.
- **Advancement (`> 0.75`):** After each pair of passed atoms, run a cumulative
  **mixed check (`mix-check`)**. Only after **all** atoms in a territory pass
  (`> 0.75`), run the **integrated Tier 3 capstone (`capstone`)**.

---

### Stage 0 · Orientation (completed 2026-12-17)

- Confirmed scope (full 2D-to-3D roof measurement pipeline at Tier 3), regrouped
  into 5 cohesive mathematical territories / 22 atoms, with checks in T3 Code chat
  (LaTeX enabled) and online reference index at
  `sources/roof-measurement/online-resources.md`.

---

### Stage 1 · T1 — Single-View Projective Geometry & Monocular Limits *(5 atoms)*

- **Concept id:** `roof-measurement:t1-camera-single-view`
- **Atoms:**
  1. `roof-measurement:t1-a1-pinhole-se3-scale` — Pinhole projection $\tilde{\mathbf{x}} \sim \mathbf{K}[\mathbf{R}\mid\mathbf{t}]\tilde{\mathbf{X}}$, $SE(3)$ chains, pixel→ray back-projection, proof of scale invariance $(\lambda\mathbf{X}, \lambda\mathbf{t})$.
  2. `roof-measurement:t1-a2-distortion-zhang` — Radial/tangential lens distortion ($k_1, k_2, p_1, p_2$), Zhang checkerboard calibration & undistortion pipeline.
     - *Mix 1 (A1+A2).*
  3. `roof-measurement:t1-a3-vanishing-points-lsd` — Vanishing points $\mathbf{v} \sim \mathbf{K}\mathbf{R}\mathbf{d}$, horizon $\mathbf{l}_\infty = \mathbf{v}_1 \times \mathbf{v}_2$, Manhattan orientation, LSD + VP clustering. *(Quick refresher if needed: projective line cross product $\mathbf{p}_1 \times \mathbf{p}_2$.)*
  4. `roof-measurement:t1-a4-homography-rectification` — Planar homography $\mathbf{x}' \sim \mathbf{H}\mathbf{x}$ (4-point DLT), facade metric rectification & recessed/off-plane anchor scale error. *(Quick refresher if needed: SVD nullspace.)*
     - *Mix 2 (A1–A4).*
  5. `roof-measurement:t1-a5-foreshortening-identifiability` — Vector foreshortening $A_{\text{proj}} \approx \frac{f^2}{Z^2}A_{\text{true}}|\mathbf{n}\cdot\mathbf{v}|$ (front-elevation vs. nadir), geometric depth/pitch ambiguity vs. hard occlusion.
- **T1 Capstone** *(after A1–A5 all `> 0.75`)*: Quantitative single-view audit (rectify facade with $\mathbf{K}, k_1$ + wall anchor, compute front vs. nadir foreshortening ratios, prove numerically why off-plane roof area stays underdetermined).
- **Serves:** done-when 1.

---

### Stage 2 · T2 — Two-View Geometry, Correspondence & Robust Estimation *(4 atoms)*

- **Concept id:** `roof-measurement:t2-multiview-sfm` · **Prereq floor:** T1 @ R2.
- **Atoms:**
  1. `roof-measurement:t2-a1-epipolar-essential-fundamental` — $\mathbf{E} = [\mathbf{t}]_\times\mathbf{R}$, $\mathbf{F} = \mathbf{K}'^{-T}\mathbf{E}\mathbf{K}^{-1}$, $\mathbf{x}'^T\mathbf{F}\mathbf{x}=0$, SVD pose extraction & cheirality. *(Quick refresher if needed: skew-symmetric matrix $[\mathbf{t}]_\times$.)*
  2. `roof-measurement:t2-a2-matching-ransac` — SIFT vs. SuperPoint+LightGlue matching, Sampson/epipolar inlier distance, RANSAC budget $N = \frac{\log(1-p)}{\log(1-w^s)}$ (5-pt vs. 8-pt), shingle/glare outliers.
     - *Mix 1 (A1+A2).*
  3. `roof-measurement:t2-a3-triangulation-parallax` — DLT triangulation, baseline-to-depth ratio $B/Z$, depth error scaling $\sigma_Z \propto Z^2/(fB)$.
  4. `roof-measurement:t2-a4-incremental-sfm` — COLMAP incremental SfM loop, PnP registration, track management, global gauge freedom & textureless/glossy failure modes.
     - *Mix 2 (A1–A4).*
- **T2 Capstone** *(after A1–A4 all `> 0.75`)*: 3-view walk-around analysis (matcher + minimal solver choice, RANSAC budget, gable-peak triangulation + $\sigma_Z$, glossy-roof diagnosis).
- **Serves:** done-when 2.

---

### Stage 3 · T3 — Global Nonlinear Optimization, Densification & Uncertainty *(5 atoms)*

- **Concept id:** `roof-measurement:t3-global-dense` · **Prereq floor:** T2 @ R2.
- **Atoms:**
  1. `roof-measurement:t3-a1-nonlinear-least-squares` — Gauss–Newton & Levenberg–Marquardt ($\mathbf{J}^T\mathbf{J}\Delta\theta = -\mathbf{J}^T\mathbf{r}$), Jacobian linearization, Huber/Cauchy robust kernels. *(Quick refresher if needed: multivariable Taylor expansion.)*
  2. `roof-measurement:t3-a2-bundle-adjustment-schur` — Sparse BA reprojection objective, $SE(3)$ tangent updates, Schur complement block elimination ($O((m+n)^3) \to O(m^3)$).
     - *Mix 1 (A1+A2).*
  3. `roof-measurement:t3-a3-scale-locking-sensor-fusion` — GPS/RTK, IMU/VIO, LiDAR & known-dimension residuals in a joint factor graph / BA objective.
  4. `roof-measurement:t3-a4-dense-mvs-vs-neural` — MVS photometric consistency vs. NeRF/3DGS volumetric/splat representations and why neural 10–20% error tails fail contractor bids.
     - *Mix 2 (A1–A4).*
  5. `roof-measurement:t3-a5-jacobian-uncertainty` — First-order covariance propagation $\Sigma_{\mathbf{y}} = \mathbf{J}\Sigma_{\mathbf{x}}\mathbf{J}^T$ from 3D vertices to facet normals, pitch, and area.
- **T3 Capstone** *(after A1–A5 all `> 0.75`)*: BA + scale-anchor + MVS stack design for phone walk-around vs. RTK drone (joint residuals, Schur speedup, vertex→area covariance bound, neural-prior rejection).
- **Serves:** done-when 3.

---

### Stage 4 · T4 — Semantic Parsing & Piecewise-Planar Roof Origami *(4 atoms)*

- **Concept id:** `roof-measurement:t4-semantic-roof-fitting` · **Prereq floor:** T3 @ R2.
- **Atoms:**
  1. `roof-measurement:t4-a1-semantic-parsing` — Mask2Former/SAM 2D→3D label projection, tree/chimney/gutter filtering & mask-bleed area bias.
  2. `roof-measurement:t4-a2-plane-fitting-svd` — $\mathbf{n}^T\mathbf{X}+d=0$ ($\|\mathbf{n}\|=1$), 3D RANSAC plane extraction & orthogonal PCA/SVD regression vs. biased vertical LS on steep gables. *(Quick refresher if needed: SVD smallest singular vector.)*
     - *Mix 1 (A1+A2).*
  3. `roof-measurement:t4-a3-intersections-topology` — Exact 3D plane–plane intersection lines (ridges/valleys/hips), roof topology graphs, half-edge meshes, straight skeleton & architectural constraints.
  4. `roof-measurement:t4-a4-polyfit-watertight-ilp` — PolyFit candidate-face slicing & binary ILP (fitting + coverage + complexity subject to watertight manifold edge constraints); non-planar/occluded failure modes.
     - *Mix 2 (A1–A4).*
- **T4 Capstone** *(after A1–A4 all `> 0.75`)*: Twin-gable roof origami design (SVD plane fit, exact 3D valley line, PolyFit binary ILP formulation, tree-occlusion & dormer QA gate).
- **Serves:** done-when 4.

---

### Stage 5 · T5 — Metric Takeoffs, Error Budgets & Acquisition Design *(4 atoms)*

- **Concept id:** `roof-measurement:t5-takeoffs-uncertainty` · **Prereq floor:** T4 @ R2, T1 @ R2.
- **Atoms:**
  1. `roof-measurement:t5-a1-facet-metrology` — Pitch $\theta = \arccos(\mathbf{n}\cdot\hat{\mathbf{z}})$, rise/run $= 12\tan\theta$, sloped area $A_{\text{true}} = A_{\text{horiz}}/\cos\theta = A_{\text{horiz}}\sqrt{1+(\text{rise}/\text{run})^2}$, roofing squares.
  2. `roof-measurement:t5-a2-edges-waste-bom` — Half-edge classification (ridge, hip, valley, rake, eave, step/wall flashing), cut-up waste heuristics (8–10% vs. 15–18%), CAD→XML/BOM.
     - *Mix 1 (A1+A2).*
  3. `roof-measurement:t5-a3-error-budgets-bounds` — Applying T3 A5 ($\Sigma_{\text{area}} = \mathbf{J}\Sigma_{\mathbf{X}}\mathbf{J}^T$) to pitch sensitivity $\partial A/\partial\theta$, ~0.75" edge / 1–2% area tolerance checks, statistical vs. unobservable occlusion bounds.
  4. `roof-measurement:t5-a4-acquisition-feasibility` — Aerial/RTK vs. ground multi-view+IMU/LiDAR vs. single-view trade-offs; formal solved / hard-frontier / fundamentally unsolvable taxonomy.
     - *Mix 2 (A1–A4).*
- **T5 / Final Course Capstone** *(after A1–A4 all `> 0.75`)*: Complete Tier 3 pipeline design & numerical audit for a multi-pitch, partially occluded house graded against all six done-when items.
- **Serves:** done-when 5–6.

---

### Cutoff & What Changes This Plan

- **Cutoff:** Once all six done-when items are demonstrated through the final integrated capstone, stop assigning new material, keep active-only reviews, and optionally freeze the domain (`fsrs_scheduler.py set-lifecycle --domain roof-measurement --state dormant`).
- **Forgotten prerequisite:** Deliver a 30–60s `refresher` (5–8 lines max), then continue immediately.
- **"I don't know" on `pre-check`:** Never shame or block — advance directly to the atom's advanced worked example.
- **Meta-ethics return:** Restore `.study/archive/2026-12-17-meta-ethics/` (preserving roof-measurement state safely); Postgres `meta-ethics` data is intact.

## Revision log

- 2026-12-17: Parked T1 R1 due review `q-03d88041` (front-vs-nadir foreshortening) as non-blocking for T1 A1; learner reported prerequisite gaps in unit normals, focal length/depth, and trig/arctan. Added a quick refresher and will reopen foreshortening in T1 A5 after vector/trig basics are in place.
- 2026-12-17: Regrouped curriculum into **5 cohesive territories / 22 atoms** under `math-atom-triad` (`domain_specs/roof-measurement.yaml` updated with `anki_opt_in: true`), superseded reskinned Tier 3 check `q-7e037691`, and corrected/removed the inverted front-elevation vs. nadir foreshortening "misconception" note from `q-3f8a2c1d`.
- 2026-12-17: Online-resources research subagent completed `sources/roof-measurement/online-resources.md` (30 curated resources + top-8 recommendations).
- 2026-12-17: `q-3f8a2c1d` graded 🟠 0.55 (partial) on T1 R1 conceptual check; moved to atomized Tier 3 plan.
- 2026-12-17: Goal switched from meta-ethics to 2D-to-3D roof measurement (entire syllabus, Tier 3); meta-ethics archived at `.study/archive/2026-12-17-meta-ethics/`.
