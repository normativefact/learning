<!-- GENERATED FROM POSTGRES (study_dev) — DO NOT EDIT BY HAND. Refresh via `uv run python scripts/render_vault_views.py`. -->

# roof-measurement — Knowledge Map

← [[views/index|All domains]] · [[views/roof-measurement/progress|Progress]]

## Goal: Turn photographs into metric 3D roof takeoffs — the 2D-to-3D roof measurement pipeline (Tier 3) (`roof-measurement:goal`)

- **Status:** `source_grounded` · **Kind:** `goal`
- **R0 gist:** Measure a roof from imagery by recovering calibrated 3D geometry, fitting crisp planar roof facets, and computing sloped areas, pitch, linear takeoffs, waste, and uncertainty.
- **R1 intuition:** Cameras flatten 3D into 2D rays; multi-view geometry, bundle adjustment, and dense reconstruction recover rigid geometry up to scale; semantic/planar fitting turns noisy scans into roof origami; takeoff math converts facets into squares, edges, waste, and error bounds—bounded by occlusion and missing scale.

## Territory Graph

```mermaid
flowchart TD
    n_roof_measurement_t1_camera_single_view["T1 · Single-View Projective Geometry & Monocular Limits"]
    n_roof_measurement_t2_multiview_sfm["T2 · Two-View Geometry, Correspondence & Robust Estimation"]
    n_roof_measurement_t3_global_dense["T3 · Global Nonlinear Optimization, Densification & Uncertainty"]
    n_roof_measurement_t4_semantic_roof_fitting["T4 · Semantic Parsing & Piecewise-Planar Roof Origami"]
    n_roof_measurement_t5_takeoffs_uncertainty["T5 · Metric Takeoffs, Error Budgets & Acquisition Design"]
    n_roof_measurement_t1_camera_single_view -.->|contrasts| n_roof_measurement_t2_multiview_sfm
    n_roof_measurement_t2_multiview_sfm -->|requires R0→R1| n_roof_measurement_t1_camera_single_view
    n_roof_measurement_t3_global_dense -->|requires R0→R1| n_roof_measurement_t2_multiview_sfm
    n_roof_measurement_t4_semantic_roof_fitting -->|requires R0→R1| n_roof_measurement_t3_global_dense
    n_roof_measurement_t5_takeoffs_uncertainty -->|requires R0→R1| n_roof_measurement_t1_camera_single_view
    n_roof_measurement_t5_takeoffs_uncertainty -->|requires R0→R1| n_roof_measurement_t4_semantic_roof_fitting
```

## Territories

### T1 · Single-View Projective Geometry & Monocular Limits (`roof-measurement:t1-camera-single-view`)

- **Status:** `source_grounded` · **Kind:** `territory` · **Zoom:** `1`
- **R0 gist** (`source_grounded`): A calibrated camera maps 3D points to 2D rays via projective algebra; one view leaves depth and absolute scale unidentifiable without a coplanar metric anchor.
- **R1 intuition** (`source_grounded`): Intrinsics K, extrinsics [R|t] in SE(3), and lens undistortion turn pixels into clean rays. Vanishing points recover scene orientation and planar homographies rectify flat facades, yet global scaling (lambda X, lambda t) leaves pixels invariant, foreshortening obeys |n.v|, and occluded surfaces contribute zero photons.
- **Relations:** `contrasts` → `roof-measurement:t2-multiview-sfm`, `encompasses` → `roof-measurement:t1-a1-pinhole-se3-scale`, `encompasses` → `roof-measurement:t1-a2-distortion-zhang`, `encompasses` → `roof-measurement:t1-a3-vanishing-points-lsd`, `encompasses` → `roof-measurement:t1-a4-homography-rectification`, `encompasses` → `roof-measurement:t1-a5-foreshortening-identifiability`
- **Zoom-in subconcepts:**
  - `roof-measurement:t1-a1-pinhole-se3-scale` **A1 · Pinhole projection, SE(3), back-projected rays & scale invariance** (`atom`, `source_grounded`) — Projective camera x ~ K[R|t]X, pixel-to-ray back-projection, and invariance under global scale (lambda X, lambda t).
  - `roof-measurement:t1-a2-distortion-zhang` **A2 · Lens distortion & Zhang checkerboard calibration** (`atom`, `source_grounded`) — Radial/tangential distortion (k1, k2, p1, p2), checkerboard homography constraints on K, and pre-geometry undistortion.
  - `roof-measurement:t1-a3-vanishing-points-lsd` **A3 · Vanishing points, horizon & Manhattan orientation (LSD + VP)** (`atom`, `source_grounded`) — v ~ K R d, vanishing line l_inf = v1 x v2, Manhattan-world orientation recovery, and LSD + VP clustering.
  - `roof-measurement:t1-a4-homography-rectification` **A4 · Planar homography (4-pt DLT) & metric facade rectification** (`atom`, `source_grounded`) — Planar transform x' ~ H x, coplanar metric anchor scaling, and exact bias when the anchor lies on a recessed/off-plane surface.
  - `roof-measurement:t1-a5-foreshortening-identifiability` **A5 · Foreshortening (front vs. nadir) & single-view identifiability** (`atom`, `source_grounded`) — Vector foreshortening A_proj ~ (f^2/Z^2) A_true |n.v| contrasting front-elevation vs. nadir views, separating geometric ambiguity from hard occlusion.

> [!quote]- Sources & Evidence
> - [[sources/roof-measurement/syllabus#3. The 2D-to-3D Problem: Coarse Picture & Progressive Syllabus|syllabus §3]] (`syllabus`, exact) — Syllabus Modules 1–2 (camera flattening; single-view geometry & scale traps), Tier 3 column.
> - [[sources/roof-measurement/syllabus#4. Limitations: Solved, Hard, and Fundamentally Unsolvable|syllabus §4]] (`syllabus`, exact) — Pure monocular scale unidentifiability; single view cannot determine metric area.
> - [[sources/roof-measurement/syllabus#2. What Goes Into Measuring This Roof Effectively|syllabus §2]] (`syllabus`, exact) — Reference-object scaling and capture strategies.
> - `q-3f8a2c1d (score 0.55, 2026-12-17)` (`learner`, fuzzy) — T1 Tier 1-2 check orange; targeted worked-example we-t1-001 presented on foreshortening and single-view limits.
> - `q-3f8a2c1d (score 0.55, 2026-12-17)` [R1] (`learner`, fuzzy) — Partial: got coplanar scale limit, recessed-plane anchor, and hidden-rear occlusion; foreshortening comparison inverted/self-contradictory and omitted per-facet orientation/scale requirement and explicit A occlusion/depth limit.
> - `learner follow-up 2026-12-17 (physics corrected)` [R1] (`learner`, exact) — Resolved missing B info (per-facet depth+pitch) and A geometric-vs-visibility split. Prior foreshortening misconception flag removed: for a horizontal front camera looking at front-facing slopes, a shallower roof has smaller |n.v| = sin(pitch) and is compressed more than a steeper slope (opposite of top-down nadir view).

### T2 · Two-View Geometry, Correspondence & Robust Estimation (`roof-measurement:t2-multiview-sfm`)

- **Status:** `source_grounded` · **Kind:** `territory` · **Zoom:** `1`
- **R0 gist** (`source_grounded`): Overlapping views turn parallax into 3D depth by pairing epipolar algebra with RANSAC outlier rejection, triangulation, and incremental SfM.
- **R1 intuition** (`source_grounded`): Epipolar geometry (E=[t]_x R, F) constrains correspondences across views. Feature matchers plus RANSAC (5-pt/8-pt) reject repeated-shingle and glare outliers; DLT triangulation recovers 3D depth with uncertainty scaling as Z^2/(fB); incremental SfM recovers camera poses and a sparse cloud up to one unknown global scale.
- **Prerequisite floors:** `roof-measurement:t1-camera-single-view` (T1 · Single-View Projective Geometry & Monocular Limits) @ R1 (for R0+)
- **Relations:** `encompasses` → `roof-measurement:t2-a1-epipolar-essential-fundamental`, `encompasses` → `roof-measurement:t2-a2-matching-ransac`, `encompasses` → `roof-measurement:t2-a3-triangulation-parallax`, `encompasses` → `roof-measurement:t2-a4-incremental-sfm`
- **Zoom-in subconcepts:**
  - `roof-measurement:t2-a1-epipolar-essential-fundamental` **A1 · Epipolar geometry (E, F, x'^T F x = 0 & SVD pose recovery)** (`atom`, `source_grounded`) — Essential matrix E=[t]_x R, Fundamental matrix F, epipolar line constraint, and cheirality disambiguation of the 4 SVD poses.
  - `roof-measurement:t2-a2-matching-ransac` **A2 · Feature matching (SIFT / SuperPoint+LightGlue) & RANSAC** (`atom`, `source_grounded`) — Cross-view matching on roofs, Sampson/epipolar inlier distance, RANSAC budget N = log(1-p)/log(1-w^s), and 5-pt vs. 8-pt exponential advantage.
  - `roof-measurement:t2-a3-triangulation-parallax` **A3 · Linear triangulation (DLT) & parallax depth error** (`atom`, `source_grounded`) — Intersecting viewing rays via DLT, baseline-to-depth ratio B/Z, and depth uncertainty scaling sigma_Z ~ Z^2/(fB).
  - `roof-measurement:t2-a4-incremental-sfm` **A4 · Incremental Structure-from-Motion (COLMAP, PnP, scale gauge)** (`atom`, `source_grounded`) — 2-view init, PnP camera registration, track building, global scale freedom, and glossy/wet/repeated-shingle failure modes.

> [!quote]- Sources & Evidence
> - [[sources/roof-measurement/syllabus#3. The 2D-to-3D Problem: Coarse Picture & Progressive Syllabus|syllabus §3]] (`syllabus`, exact) — Syllabus Module 3 (multi-view depth & parallax), Tier 3 column.
> - [[sources/roof-measurement/syllabus#2. What Goes Into Measuring This Roof Effectively|syllabus §2]] (`syllabus`, exact) — 6-stage pipeline steps 1–3: capture/calibration, feature matching & pose recovery, dense geometry.
> - [[sources/roof-measurement/syllabus#4. Limitations: Solved, Hard, and Fundamentally Unsolvable|syllabus §4]] (`syllabus`, exact) — Textureless & reflective surfaces are a hard-frontier failure mode for feature matching.

### T3 · Global Nonlinear Optimization, Densification & Uncertainty (`roof-measurement:t3-global-dense`)

- **Status:** `source_grounded` · **Kind:** `territory` · **Zoom:** `1`
- **R0 gist** (`source_grounded`): Nonlinear least squares on manifolds jointly refines all cameras and 3D points, locks metric scale via sensor residuals, densifies surfaces, and propagates Jacobian covariance.
- **R1 intuition** (`source_grounded`): Gauss-Newton/LM with robust losses and Schur-complement sparse bundle adjustment pull noisy SfM rigid. RTK/GPS, IMU/VIO, LiDAR, or known-dimension residuals lock metric scale; MVS densifies the surface (contrasted with neural error tails); and the same Jacobian J propagates 3D vertex covariance into facet normals, pitch, and area.
- **Prerequisite floors:** `roof-measurement:t2-multiview-sfm` (T2 · Two-View Geometry, Correspondence & Robust Estimation) @ R1 (for R0+)
- **Relations:** `encompasses` → `roof-measurement:t3-a1-nonlinear-least-squares`, `encompasses` → `roof-measurement:t3-a2-bundle-adjustment-schur`, `encompasses` → `roof-measurement:t3-a3-scale-locking-sensor-fusion`, `encompasses` → `roof-measurement:t3-a4-dense-mvs-vs-neural`, `encompasses` → `roof-measurement:t3-a5-jacobian-uncertainty`
- **Zoom-in subconcepts:**
  - `roof-measurement:t3-a1-nonlinear-least-squares` **A1 · Nonlinear least squares (Gauss-Newton, LM & robust kernels)** (`atom`, `source_grounded`) — Linearizing residuals via Jacobian J, normal equations J^T J delta = -J^T r, LM damping, and Huber/Cauchy outlier protection.
  - `roof-measurement:t3-a2-bundle-adjustment-schur` **A2 · Sparse Bundle Adjustment, SE(3) updates & Schur complement** (`atom`, `source_grounded`) — Joint reprojection error minimization, operational SE(3) tangent updates, and Schur-complement block elimination O((m+n)^3) -> O(m^3).
  - `roof-measurement:t3-a3-scale-locking-sensor-fusion` **A3 · Metric scale locking & sensor fusion (RTK/GPS, VIO, LiDAR)** (`atom`, `source_grounded`) — Adding RTK/GPS, IMU/VIO, LiDAR, or known-dimension residuals to a joint factor graph/BA objective to eliminate scale gauge freedom.
  - `roof-measurement:t3-a4-dense-mvs-vs-neural` **A4 · Dense surface recovery: MVS vs. NeRF / 3D Gaussian Splatting** (`atom`, `source_grounded`) — Photometric patch-match MVS vs. neural volumetric/splat rendering and why plausible neural priors carry 10-20% error tails.
  - `roof-measurement:t3-a5-jacobian-uncertainty` **A5 · First-order Jacobian uncertainty propagation** (`atom`, `source_grounded`) — Propagating 3D vertex covariance Sigma_y = J Sigma_x J^T from BA/triangulation into facet normals, pitch, and area variance.

> [!quote]- Sources & Evidence
> - [[sources/roof-measurement/syllabus#3. The 2D-to-3D Problem: Coarse Picture & Progressive Syllabus|syllabus §3]] (`syllabus`, exact) — Syllabus Module 4 (global optimization) and coarse bundle-adjustment intuition, Tier 3 column.
> - [[sources/roof-measurement/syllabus#2. What Goes Into Measuring This Roof Effectively|syllabus §2]] (`syllabus`, exact) — 6-stage pipeline: dense 3D geometry generation and calibration/scale anchors.
> - [[sources/roof-measurement/syllabus#4. Limitations: Solved, Hard, and Fundamentally Unsolvable|syllabus §4]] (`syllabus`, exact) — Sparse-view metric AI priors: plausible generative geometry carries a 10–20% error tail.

### T4 · Semantic Parsing & Piecewise-Planar Roof Origami (`roof-measurement:t4-semantic-roof-fitting`)

- **Status:** `source_grounded` · **Kind:** `territory` · **Zoom:** `1`
- **R0 gist** (`source_grounded`): Classify the 3D scene and convert noisy meshes/point clouds into crisp intersecting planes and a watertight polyhedral roof wireframe.
- **R1 intuition** (`source_grounded`): Mask2Former/SAM separates roof facets from trees, chimneys, and walls; 3D RANSAC + orthogonal PCA/SVD regression fits crisp planes (n^T X + d = 0); plane-plane intersections yield exact 3D ridges/valleys/hips/eaves; and PolyFit binary ILP selects a watertight manifold mesh enforcing architectural constraints.
- **Prerequisite floors:** `roof-measurement:t3-global-dense` (T3 · Global Nonlinear Optimization, Densification & Uncertainty) @ R1 (for R0+)
- **Relations:** `encompasses` → `roof-measurement:t4-a1-semantic-parsing`, `encompasses` → `roof-measurement:t4-a2-plane-fitting-svd`, `encompasses` → `roof-measurement:t4-a3-intersections-topology`, `encompasses` → `roof-measurement:t4-a4-polyfit-watertight-ilp`, `related` → `roof-measurement:t5-takeoffs-uncertainty`
- **Zoom-in subconcepts:**
  - `roof-measurement:t4-a1-semantic-parsing` **A1 · Semantic & instance parsing (Mask2Former / SAM 2D->3D)** (`atom`, `source_grounded`) — Projecting 2D semantic/instance masks onto 3D geometry to separate roof facets from trees, chimneys, and gutters, and bounding mask bias.
  - `roof-measurement:t4-a2-plane-fitting-svd` **A2 · 3D plane fitting: 3D RANSAC & orthogonal PCA/SVD regression** (`atom`, `source_grounded`) — Plane parameterization n^T X + d = 0 (||n||=1), 3D RANSAC extraction, and orthogonal SVD regression vs. biased vertical LS on steep gables.
  - `roof-measurement:t4-a3-intersections-topology` **A3 · Plane-plane intersections & roof topology graphs** (`atom`, `source_grounded`) — Exact 3D ridge/valley/hip intersection lines, half-edge meshes, straight skeleton, and architectural constraints (horizontal eaves, vertical walls).
  - `roof-measurement:t4-a4-polyfit-watertight-ilp` **A4 · Watertight polyhedral selection (PolyFit / binary ILP)** (`atom`, `source_grounded`) — Candidate face slicing + binary ILP balancing data fitting, coverage, and complexity under manifold edge constraints; non-planar/occluded failures.

> [!quote]- Sources & Evidence
> - [[sources/roof-measurement/syllabus#3. The 2D-to-3D Problem: Coarse Picture & Progressive Syllabus|syllabus §3]] (`syllabus`, exact) — Syllabus Module 5 (semantic parsing & origami fitting), Tier 3 column.
> - [[sources/roof-measurement/syllabus#2. What Goes Into Measuring This Roof Effectively|syllabus §2]] (`syllabus`, exact) — 6-stage pipeline steps 4–5 (semantic segmentation, planar primitive & wireframe fitting).
> - [[sources/roof-measurement/syllabus#4. Limitations: Solved, Hard, and Fundamentally Unsolvable|syllabus §4]] (`syllabus`, exact) — Complex & non-planar architecture stays a hard-frontier/human-CAD-QA problem.

### T5 · Metric Takeoffs, Error Budgets & Acquisition Design (`roof-measurement:t5-takeoffs-uncertainty`)

- **Status:** `source_grounded` · **Kind:** `territory` · **Zoom:** `1`
- **R0 gist** (`source_grounded`): Convert watertight roof facets into contractor-grade quantities (squares, pitch, linear edges, waste) with quantitative error bounds and defensible acquisition choices.
- **R1 intuition** (`source_grounded`): Facet normals yield pitch theta = arccos(n.z_hat) and sloped area A_horiz/cos(theta). Half-edge classification prices ridges, valleys, hips, rakes, eaves, and flashing plus cut-up waste. Jacobian error propagation checks pitch sensitivity against ~0.75-inch / 1-2% tolerances and separates statistical bounds from hard occlusion, scale, and sub-surface limits.
- **Prerequisite floors:** `roof-measurement:t1-camera-single-view` (T1 · Single-View Projective Geometry & Monocular Limits) @ R1 (for R0+), `roof-measurement:t4-semantic-roof-fitting` (T4 · Semantic Parsing & Piecewise-Planar Roof Origami) @ R1 (for R0+)
- **Relations:** `encompasses` → `roof-measurement:t5-a1-facet-metrology`, `encompasses` → `roof-measurement:t5-a2-edges-waste-bom`, `encompasses` → `roof-measurement:t5-a3-error-budgets-bounds`, `encompasses` → `roof-measurement:t5-a4-acquisition-feasibility`
- **Zoom-in subconcepts:**
  - `roof-measurement:t5-a1-facet-metrology` **A1 · Facet metrology: pitch, sloped area & roofing squares** (`atom`, `source_grounded`) — Pitch theta = arccos(n.z_hat), rise/run = 12 tan(theta), sloped area A_true = A_horiz/cos(theta), and roofing squares (100 sq ft).
  - `roof-measurement:t5-a2-edges-waste-bom` **A2 · Linear edge takeoffs, waste heuristics & CAD->BOM** (`atom`, `source_grounded`) — Half-edge classification (ridge, hip, valley, rake, eave, step/wall flashing), cut-up waste factors (8-10% vs. 15-18%), and automated BOM.
  - `roof-measurement:t5-a3-error-budgets-bounds` **A3 · Error budgets & occluded-zone confidence bounds** (`atom`, `source_grounded`) — Applying Jacobian propagation to pitch sensitivity dA/dtheta, checking ~0.75-inch / 1-2% tolerances, and separating statistical from occlusion bounds.
  - `roof-measurement:t5-a4-acquisition-feasibility` **A4 · Acquisition design & solved / hard / unsolvable taxonomy** (`atom`, `source_grounded`) — Comparing aerial/RTK vs. ground multi-view+IMU/LiDAR vs. single-view heuristics and enforcing hard physical/information-theoretic walls.

> [!quote]- Sources & Evidence
> - [[sources/roof-measurement/syllabus#1. Customer Expectations & Core Problems Solved|syllabus §1]] (`syllabus`, exact) — What a contractor-grade roof measurement must deliver: squares, facet breakdown, pitch, linear takeoffs, waste factor.
> - [[sources/roof-measurement/syllabus#2. What Goes Into Measuring This Roof Effectively|syllabus §2]] (`syllabus`, exact) — Capture strategies compared (aerial vs ground multi-view vs single-view heuristic); pipeline step 6 takeoff computation.
> - [[sources/roof-measurement/syllabus#3. The 2D-to-3D Problem: Coarse Picture & Progressive Syllabus|syllabus §3]] (`syllabus`, exact) — Syllabus Module 6 (metric takeoffs & uncertainty), Tier 3 column.
> - [[sources/roof-measurement/syllabus#4. Limitations: Solved, Hard, and Fundamentally Unsolvable|syllabus §4]] (`syllabus`, exact) — Limitations: effectively solved, partially solvable frontier, fundamentally unsolvable.

## Open Gaps & Disputes

> [!warning]- Recorded gaps
> - `roof-measurement:goal` (gap): Briefing has no citations or derivations and the referenced photos are not stored in the vault; Tier 3 detail beyond the briefing is marked model/inferred until local references are added. ([[sources/roof-measurement/syllabus|syllabus]])

