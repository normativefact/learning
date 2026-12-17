# 2D-to-3D Roof Measurement: from photographs to metric roof takeoffs

Status: confirmed 2026-12-17 (regrouped 2026-12-17 into 5 territories / 22 atoms under `math-atom-triad`)
Confirmed: yes (learner confirmed 5-territory / 22-atom learning regrouping + `math-atom-triad` with mandatory Anki flashcards and quick refreshers)
Created: 2026-12-17
Goal: `.study/goal.md`
Source: `sources/roof-measurement/syllabus.md`, `sources/roof-measurement/online-resources.md`
Domain spec: `domain_specs/roof-measurement.yaml` (`method: math-atom-triad`, `anki_opt_in: true`)

**The goal in one line:** Master the full 2D-to-3D roof measurement pipeline at
**Tier 3 (applied engineering & algorithms)** across **5 territories (22
mathematical/algorithmic atoms)** so you can derive and execute the pipeline
from calibrated camera rays to watertight piecewise-planar roof origami and
error-bounded contractor takeoffs—and prove where accuracy and observability stop.

**Learning contract (`math-atom-triad`):**
- Work **atom by atom** within each territory:
  1. **Quick refresher** (30–60s, 5–8 lines max) whenever an already-learned prerequisite needs a fast memory jog.
  2. **Pre-question** (`pre-check`): cold placement attempt (never blocks or shames; excluded from FSRS penalties).
  3. **Advanced worked example** (`worked-example`): high-information, step-by-step with worked numbers/symbols, explicit coordinate frames & sign checks, derivations/"why this step", assumptions, units, sanity checks, edge cases/traps, and "what would change if…" (no hidden graded question inside).
  4. **Post-question** (`check`): fresh transfer requiring real math/symbolic work and at least one novel operation/formula/concept not in any prior check (reject look-alike reskins), plus **mandatory atomic Anki flashcards** (`--atomicity atomic --anki-eligible`) pushed after atom completion/batch.
- After each **pair of passed atoms (`> 0.75`)**, run a cumulative **mixed check (`mix-check`)**.
- Only after **all** atoms in a territory pass (`> 0.75`), run an **integrated Tier 3 capstone (`capstone`)** genuinely requiring the full chain.

## The five optimal territories (22 atoms)

### T1 · Single-View Projective Geometry & Monocular Limits *(5 atoms)*

- **R0 gist:** A calibrated camera maps 3D points to 2D rays via projective algebra; one view leaves depth and absolute scale unidentifiable without a coplanar metric anchor.
- **R1 intuition:** Intrinsics $\mathbf{K}$, extrinsics $[\mathbf{R}\mid\mathbf{t}] \in SE(3)$, and lens undistortion turn pixels into clean rays. Vanishing points recover scene orientation, and planar homographies rectify flat facades—yet projection is invariant to global scaling $(\lambda\mathbf{X}, \lambda\mathbf{t})$, foreshortening depends explicitly on $|\mathbf{n}\cdot\mathbf{v}|$, and occluded surfaces contribute zero photons.
- **Atoms:**
  - **A1:** Pinhole projection, $SE(3)$, back-projected rays & scale invariance ($\tilde{\mathbf{x}} \sim \mathbf{K}[\mathbf{R}\mid\mathbf{t}]\tilde{\mathbf{X}}$).
  - **A2:** Radial/tangential lens distortion, Zhang's checkerboard calibration & undistortion.
  - *Mix 1 (A1+A2).*
  - **A3:** Vanishing points ($\mathbf{v} \sim \mathbf{K}\mathbf{R}\mathbf{d}$), horizon ($\mathbf{l}_\infty = \mathbf{v}_1 \times \mathbf{v}_2$), Manhattan orientation & LSD/VP clustering.
  - **A4:** Planar homography ($\mathbf{x}' \sim \mathbf{H}\mathbf{x}$, 4-point DLT), facade rectification & off-plane/recessed anchor bias.
  - *Mix 2 (A1–A4).*
  - **A5:** Foreshortening ($A_{\text{proj}} \approx \frac{f^2}{Z^2}A_{\text{true}}|\mathbf{n}\cdot\mathbf{v}|$, front-elevation vs. nadir views) & single-view identifiability vs. hard occlusion.
- **Why it matters:** Done-when 1; establishes exact camera algebra and monocular limits before multi-view geometry.

### T2 · Two-View Geometry, Correspondence & Robust Estimation *(4 atoms)*

- **R0 gist:** Overlapping views turn parallax into 3D depth by pairing epipolar algebra with robust outlier rejection (RANSAC) and triangulation.
- **R1 intuition:** Epipolar geometry ($\mathbf{E} = [\mathbf{t}]_\times\mathbf{R}$, $\mathbf{F}$) constrains where a point in image 1 can appear in image 2. Real roof images contain severe outliers (repeated shingles, wet glare), so learned/classical matchers are paired with RANSAC (`5-pt`/`8-pt`), DLT triangulation (whose depth error scales as $\sigma_Z \propto Z^2/(fB)$), and incremental SfM (COLMAP) up to one unknown global scale.
- **Atoms:**
  - **A1:** Epipolar geometry ($\mathbf{E}, \mathbf{F}$, $\mathbf{x}'^T\mathbf{F}\mathbf{x}=0$, SVD pose recovery & cheirality).
  - **A2:** Feature matching (SIFT vs. SuperPoint+LightGlue) & RANSAC robust estimation (Sampson distance, $N = \frac{\log(1-p)}{\log(1-w^s)}$, 5-pt vs. 8-pt).
  - *Mix 1 (A1+A2).*
  - **A3:** Linear triangulation (DLT) & parallax depth sensitivity ($\sigma_Z \propto Z^2/(fB)$).
  - **A4:** Incremental SfM (COLMAP loop, PnP registration, gauge/scale freedom, glossy/repeated-texture failure modes).
  - *Mix 2 (A1–A4).*
- **Why it matters:** Done-when 2; pairs epipolar algebra directly with RANSAC outlier rejection where it has immediate geometric meaning.

### T3 · Global Nonlinear Optimization, Densification & Uncertainty *(5 atoms)*

- **R0 gist:** Nonlinear least squares on manifolds jointly refines all cameras and 3D points, locks metric scale via sensor residuals, densifies the surface, and propagates Jacobian covariance.
- **R1 intuition:** Gauss–Newton/Levenberg–Marquardt with robust losses and Schur-complement sparse bundle adjustment pull noisy SfM estimates rigid. Adding GPS/RTK, IMU/VIO, LiDAR, or known-dimension residuals locks metric scale. Multi-View Stereo densifies the surface (contrasted with NeRF/3DGS error tails), and the *same* Jacobian $\mathbf{J}$ propagates 3D uncertainty via $\Sigma_{\mathbf{y}} = \mathbf{J}\Sigma_{\mathbf{x}}\mathbf{J}^T$.
- **Atoms:**
  - **A1:** Nonlinear least squares (Gauss–Newton, Levenberg–Marquardt, Jacobian $\mathbf{J}$, Huber/Cauchy robust kernels).
  - **A2:** Sparse Bundle Adjustment (reprojection objective, $SE(3)$ tangent perturbations, Schur complement speedup).
  - *Mix 1 (A1+A2).*
  - **A3:** Metric scale locking & sensor fusion (RTK/GPS, VIO/IMU, LiDAR, known anchors as weighted factor-graph residuals).
  - **A4:** Dense surface recovery trade-offs (MVS photometric consistency vs. NeRF/3DGS plausible-but-unbounded tails).
  - *Mix 2 (A1–A4).*
  - **A5:** First-order Jacobian uncertainty propagation ($\Sigma_{\mathbf{y}} = \mathbf{J}\Sigma_{\mathbf{x}}\mathbf{J}^T$ from vertices to normals/pitch/area).
- **Why it matters:** Done-when 3; keeps all continuous optimization and Jacobian covariance machinery together while it is fresh.

### T4 · Semantic Parsing & Piecewise-Planar Roof Origami *(4 atoms)*

- **R0 gist:** Classify the 3D scene and convert noisy meshes/point clouds into crisp intersecting planes and a watertight polyhedral roof wireframe.
- **R1 intuition:** 2D/3D semantic segmentation (Mask2Former/SAM) separates roof facets from trees, chimneys, and walls. Each facet is fitted with 3D RANSAC + orthogonal PCA/SVD regression ($\mathbf{n}^T\mathbf{X}+d=0$), adjacent planes are intersected for exact 3D ridges/valleys/rakes/eaves, and PolyFit (binary ILP over candidate faces) enforces watertight manifold topology and architectural constraints.
- **Atoms:**
  - **A1:** Semantic & instance parsing (Mask2Former/SAM 2D→3D label projection, tree/occlusion filtering, mask-bleed area bias).
  - **A2:** 3D plane parameterization & fitting ($\mathbf{n}^T\mathbf{X}+d=0$, 3D RANSAC + orthogonal PCA/SVD regression vs. biased vertical LS).
  - *Mix 1 (A1+A2).*
  - **A3:** Plane–plane intersections & roof topology graphs (3D crease lines, half-edge meshes, straight skeleton, architectural constraints).
  - **A4:** Watertight polyhedral selection (PolyFit binary ILP objective/manifold constraints & non-planar/occluded failure modes).
  - *Mix 2 (A1–A4).*
- **Why it matters:** Done-when 4; keeps all discrete/planar geometry and combinatorial topology cleanly separated from continuous BA.

### T5 · Metric Takeoffs, Error Budgets & Acquisition Design *(4 atoms)*

- **R0 gist:** Convert watertight roof facets into contractor-grade quantities (squares, pitch, linear edges, waste) with quantitative error bounds and defensible acquisition choices.
- **R1 intuition:** Facet normals give pitch $\theta = \arccos(\mathbf{n}\cdot\hat{\mathbf{z}})$ and sloped area $A_{\text{true}} = A_{\text{horiz}}/\cos\theta$. Half-edge classification prices ridges, hips, valleys, rakes, eaves, and flashing plus cut-up waste (8–10% vs. 15–18%). T3's Jacobian propagation quantifies pitch-error sensitivity ($\partial A/\partial\theta$) against contractor tolerances, separating measurable confidence intervals from hard occlusion, scale, and sub-surface limits.
- **Atoms:**
  - **A1:** Facet metrology (pitch from normal, rise/run, sloped area $A_{\text{horiz}}\sqrt{1+(\text{rise}/\text{run})^2}$, roofing squares).
  - **A2:** Linear edge takeoffs, waste heuristics & CAD→BOM (dihedral/adjacency edge classification, 8–10% vs. 15–18% waste).
  - *Mix 1 (A1+A2).*
  - **A3:** Error budgets & occluded-zone bounds ($\partial A/\partial\theta$, tolerance checks ~0.75" edge / 1–2% area, statistical vs. unobservable bounds).
  - **A4:** Acquisition design & feasibility taxonomy (aerial/RTK vs. ground multi-view vs. single-view; solved vs. hard-frontier vs. fundamentally unsolvable).
  - *Mix 2 (A1–A4).*
- **Why it matters:** Done-when 5–6 and the final integrated capstone; ties every upstream mathematical choice to real-world accuracy, cost, and trust.

## How the territories fit

- **Main chain:** T1 → T2 → T3 → T4 → T5 (each territory requires the prior territory at R2).
- **Observability woven throughout:** scale invariance (T1 A1/A5) → parallax/$B/Z$ collapse (T2 A3) → gauge locking (T3 A3) → occluded-facet topology (T4 A4) → full acquisition & error-budget synthesis (T5 A3–A4).
- **Quick prerequisite refreshers (30–60s when needed):** skew-symmetric cross product $[\mathbf{t}]_\times$ & $\mathbf{p}_1\times\mathbf{p}_2$ (before T1 A3/T2 A1); SVD nullspace $\min\|\mathbf{A}\mathbf{x}\|$ (before T1 A4/T2 A3/T4 A2); first-order multivariable Taylor expansion (before T3 A1/A5).

## Out of scope / skipped

- Full Tier 4 derivations/proofs (projective space axioms, Lie-algebra exponential derivations, full covariance derivations) unless needed just-in-time for a Tier 3 algorithm or explicitly asked.
- Photorealistic material-swap rendering implementation, catalog SKU embedding, vendor sales/pricing internals, and production multi-GPU SfM deployment.
- Treating the two single-viewpoint briefing photos as stereo evidence (and note they are not stored in the vault).
