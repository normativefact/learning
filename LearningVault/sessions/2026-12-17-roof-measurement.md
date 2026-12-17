# Session 2026-12-17 · roof-measurement

> [!note]- 02:40 · orientation · Stage 0 overview (gate)
> <!-- item:orientation-stage0-001 kind:orientation -->
> <!-- no answer marker: Stage 0 orientation gate, awaiting confirm/correct -->
>
> **Where we are.** New goal: the 2D-to-3D roof measurement syllabus, **entire
> syllabus at Tier 3 (Applied Engineering & Algorithms)**. Meta-ethics is paused
> and archived at `.study/archive/2026-12-17-meta-ethics/`; nothing is lost and
> we can resume it soon. The pasted briefing is saved locally; the two reference
> photos are not in the vault, so statements about them stay context, not data.
>
> **The goal in one line:** Learn the six-module syllabus at Tier 3 so you can
> trace how photos become a calibrated 3D roof model, a watertight
> piecewise-planar surface, and a contractor-grade takeoff—and say where accuracy
> and feasibility stop.
>
> **Map shape.** The six syllabus modules are grouped into **five coarse
> territories** (Modules 1–2 together, then 3, 4, 5, and 6 + system context).
> Tier 1/Tier 2 orient; each territory's checks drill to Tier 3; Tier 4 formulas
> stay as reference unless you ask to go deeper.
>
> ## The five coarse territories
>
> ### T1 · Cameras & single-view geometry — projection, calibration, and scale traps
>
> - **R0 gist:** A camera maps 3D points to 2D pixels by pinhole projection; one
>   view leaves depth and absolute scale underdetermined.
> - **R1 intuition:** Intrinsics **K** (focal length, principal point, distortion)
>   and extrinsics **R|t** define each pixel's viewing ray. Vanishing points,
>   horizons, and Manhattan-world assumptions expose 3D directions, and planar
>   homographies rectify flat facades like siding. But one view cannot tell a
>   giant house far away from a miniature close up: monocular scale needs a
>   metric anchor.
> - **Why it matters:** Foundation for every later stage; explains the
>   photo-only trap and reference-object scaling. First half of done-when 1.
> - **Tier 3 targets:** Zhang calibration/checkerboards, undistortion, homogeneous
>   transforms, LSD line detection, vanishing-point clustering, homography
>   warping for facades.
>
> ### T2 · Multi-view depth & SfM — matching features, epipolar geometry, triangulation
>
> - **R0 gist:** Two or more overlapping views from different positions turn
>   parallax into depth by intersecting viewing rays.
> - **R1 intuition:** Detect and match repeatable corners, reject outliers with
>   RANSAC, use epipolar geometry (F/E) to constrain matches, triangulate, and run
>   Structure-from-Motion (e.g., COLMAP) for camera poses + sparse cloud up to one
>   unknown scale—fixed by GPS/RTK/IMU/LiDAR or a known dimension. Dark, wet,
>   glossy, or repeated shingles break matching.
> - **Why it matters:** Done-when 2; explains why angles beat a single front photo.
> - **Tier 3 targets:** SIFT / SuperPoint + LightGlue, RANSAC, 8-point / 5-point
>   algorithms, Structure-from-Motion (COLMAP).
>
> ### T3 · Global optimization & dense reconstruction — bundle adjustment, MVS, sensor fusion
>
> - **R0 gist:** Jointly optimize all camera poses and 3D points to minimize
>   reprojection error, then densify the sparse cloud into a surface.
> - **R1 intuition:** Sparse SfM drifts; **bundle adjustment** solves one big
>   sparse non-linear least-squares problem (Gauss–Newton /
>   Levenberg–Marquardt, Schur complement, Lie groups SO(3)/SE(3)) over all
>   cameras and points. VIO/GPS/IMU/LiDAR fusion reduces drift and locks scale.
>   Dense MVS yields a noisy mesh; NeRFs / 3D Gaussian Splatting are dense
>   representations whose "plausible" geometry can carry a 10–20% error tail.
> - **Why it matters:** Done-when 3; bridges camera geometry to the noisy surface
>   that T4 must regularize.
> - **Tier 3 targets:** MVS, VIO, sparse bundle adjustment (Ceres Solver),
>   NeRFs / 3D Gaussian Splatting.
>
> ### T4 · Semantic parsing & origami fitting — segmentation, planes, watertight roof topology
>
> - **R0 gist:** Classify the reconstructed scene and replace noisy "melted wax"
>   with crisp, piecewise-planar roof facets and exact crease lines.
> - **R1 intuition:** 2D/3D semantic segmentation separates roof facets from
>   walls, windows, gutters, chimneys, and trees/occlusion (Mask2Former / SAM).
>   Fit planes per facet (3D RANSAC; PCA/SVD orthogonal regression), intersect
>   adjacent planes to derive ridges/valleys/rakes/eaves, and snap them into a
>   watertight polyhedral mesh / roof topology graph (straight skeleton,
>   half-edge mesh, PolyFit / binary ILP) with architectural constraints.
>   Complex/curved roofs still need human CAD QA.
> - **Why it matters:** Done-when 4; the roof stops being a point cloud and
>   becomes measurable facets, edges, and topology.
> - **Tier 3 targets:** Mask2Former / SAM masking, 3D RANSAC plane extraction,
>   roof topology graphs (straight skeleton / half-edge meshes), PolyFit.
>
> ### T5 · Metric takeoffs, uncertainty & system limits — squares, pitch, edges, error bounds
>
> - **R0 gist:** Convert fitted facets into contractor-grade quantities—sloped
>   area/squares, pitch, linear takeoffs, waste—and bound how wrong the answer
>   can be given capture method and hidden geometry.
> - **R1 intuition:** Unfold slopes: true area = horizontal footprint ×
>   √(1 + (rise/run)²); pitch from the facet normal; classify linear edges
>   (ridge, valley, rake, eave, step/wall flashing); waste rises with cut-up
>   complexity (8–10% simple vs 15–18% cut-up). Propagate 3D uncertainty into
>   area/edge confidence; confidence collapses on occluded surfaces. Compare
>   multi-angle aerial (~1–2%), ground multi-view (~2–5%), and single-view
>   heuristic (10–30%+); separate solved, hard-frontier, and fundamentally
>   unsolvable cases (hard occlusion, pure monocular scale, sub-surface).
> - **Why it matters:** Done-when 5–6 and the capstone; ties upstream choices to
>   accuracy, cost, safety, and trust.
> - **Tier 3 targets:** automated CAD-to-BOM, waste-factor heuristics based on
>   valley/rake density, confidence bounds on occluded zones, capture-strategy
>   trade-offs, uncertainty propagation.
>
> ## How the territories fit
>
> T1 → T2 → T3 → T4 → T5. Calibration/single-view projection (T1) supplies
> rays/pixel geometry for multi-view SfM (T2); sparse SfM is globally refined and
> densified (T3); dense geometry is segmented and fitted into planar roof origami
> (T4); facets/topology plus metric scale flow into takeoffs and uncertainty (T5).
> T1's monocular scale ambiguity **contrasts** with T2's multi-view parallax (an
> extra view fixes depth up to global scale, not metric scale). T4 plane
> intersections produce the linear edge types T5 prices and uses for waste
> heuristics. T5's limits loop back to T1 (scale), T3 (plausible generative
> tails), and T4 (hard occlusion/complex architecture). Read order T1 → T5; T5
> can be pulled forward as the motivating "why".
>
> ## Capstone ladder (maps to done-when)
>
> 1. **Single-view audit (T1):** With a front photo plus one assumed known object
>    (e.g., 16'×7' garage door), say what homography/vanishing-point analysis
>    recovers and why metric roof area stays underdetermined; state what
>    calibration fixes and does not.
> 2. **Multi-view trace (T2–T3):** From an 8-photo walk-around, trace feature
>    matching → epipolar constraint → triangulation → SfM → bundle adjustment →
>    MVS/scale anchor; predict failures on dark/glossy or occluded surfaces.
> 3. **Roof origami design (T4):** Sketch segmentation → plane fit →
>    plane-intersection → watertight topology for the twin-gable house, plus a
>    watertightness validation test and hidden-rear-slope handling.
> 4. **Takeoff + uncertainty (T5):** For given facet footprints/pitches or a
>    synthetic roof, compute squares, pitch, classified linear edges, waste
>    factor, and a confidence statement for measured vs occluded facets.
> 5. **System trade-off & integrated pipeline (T1–T5):** Choose capture strategy
>    + algorithm stack for contractor quoting vs homeowner visualization; compare
>    aerial / ground multi-view / single-view; classify solved, hard, and
>    unsolvable limits; produce the Tier 3 pipeline report skeleton.
>
> ## Out of scope / skipped
>
> - Tier 4 proofs/derivations unless a Tier 3 algorithm needs them or you ask
>   (projective-space theory, Lie-group math, full Jacobian derivations).
> - Photorealistic material-swap/rendering implementation, vendor internals,
>   pricing/sales, legal/warranty/ordering certification, full production stacks.
> - Using the two same-viewpoint reference photos as measurable stereo evidence.
>
> ## Gaps & source honesty
>
> The only local source is the learner-provided briefing: it maps the syllabus and
> names Tier 3 techniques but has no derivations, citations, benchmark protocols,
> or vendor methods. Tier 3 detail beyond it will be marked `model`/`inferred`;
> we can add local references if you want citations. The briefing's
> percentages/tolerances are recorded as claims, not verified measurements. Zoom-2
> map nodes are `model_only` placeholders until each territory opens.
>
> ## How to check this picture
>
> Reply with: (a) **confirm** if the five-territory grouping (six modules → five
> territories), the Tier 3 target across the whole syllabus, and the capstone
> ladder look right; (b) **correct** anything that does not match what you want;
> (c) **mark familiar** any module/territory you already know (we will skip or
> shorten its orientation); and (d) say whether Tier 3 should be strict (no Tier 4
> derivations unless requested) and whether you want local references added. No
> graded question yet — we will not start checks until you confirm or correct
> this picture.
>
> > [!quote]- Sources
> > - [[sources/roof-measurement/syllabus#3. The 2D-to-3D Problem: Coarse Picture & Progressive Syllabus|Syllabus §3]] — six-module syllabus, Tier 1–4 columns, coarse mental model
> > - [[sources/roof-measurement/syllabus#2. What Goes Into Measuring This Roof Effectively|Syllabus §2]] — capture strategies and the 6-stage pipeline
> > - [[sources/roof-measurement/syllabus#1. Customer Expectations & Core Problems Solved|Syllabus §1]] — what a roof measurement must deliver
> > - [[sources/roof-measurement/syllabus#4. Limitations: Solved, Hard, and Fundamentally Unsolvable|Syllabus §4]] — solved / hard frontier / fundamentally unsolvable
> > - [[sources/roof-measurement/syllabus#0. Framing: two photos, one viewpoint|Syllabus §0]] — same-viewpoint photos cannot yield binding measurements

> [!note]- 02:59 · orientation · T1 cameras & single-view geometry
> <!-- item:orientation-t1-001 kind:orientation -->
>
> *(Superseded 2026-12-17 by regenerated Tier 3 orientation `orientation-t1-tier3-001` in the same style as Tier 1–2.)*
>
> **T1 · Cameras & single-view geometry — orientation**
>
> **Where T1 sits on the coarse map.** The five territories form one chain: **T1 → T2 → T3 → T4 → T5**, with T5 looping back to T1's scale limits. T1 is the front door: it explains how a 3D house becomes 2D pixels and what a single image can and cannot determine. T2 adds parallax, multi-view matching, epipolar geometry, and SfM; T3 jointly optimizes poses/points and densifies geometry with metric scale fusion; T4 turns reconstruction into planar roof origami; T5 converts facets into squares, pitch, linear takeoffs, waste, and error bounds. T1's rays and calibration are the input to every later stage, and its monocular limits define the baseline that T5's capture-strategy accuracy table measures.
>
> **R0 gist.** A camera maps 3D points to 2D pixels by pinhole projection; one view leaves depth and absolute scale underdetermined.
>
> **R1 intuition.** Intrinsics **K** (focal length, principal point, lens distortion) and extrinsics **R|t** (camera pose relative to the world) define a viewing ray for each pixel. Parallel 3D lines meet at image vanishing points, horizons reveal scene orientation under assumptions such as a Manhattan world, and a planar homography rectifies a flat facade such as siding. Yet one view cannot distinguish a miniature close up from a house far away: without a metric anchor, pure monocular scale is unidentifiable.
>
> ### Tier 3 engineering mini-orientation
>
> **1. Pinhole / projective camera model.** Represent a 3D world point in homogeneous coordinates $\tilde{\mathbf{X}} = [X, Y, Z, 1]^T$ and a pixel in homogeneous image coordinates $\tilde{\mathbf{x}} = [u, v, 1]^T$. The projective camera is
>
> $$
> \tilde{\mathbf{x}} \sim \mathbf{K}\,[\mathbf{R}\mid\mathbf{t}]\,\tilde{\mathbf{X}},
> \qquad
> \mathbf{K} =
> \begin{bmatrix}
> f_x & s & c_x \\
> 0 & f_y & c_y \\
> 0 & 0 & 1
> \end{bmatrix}.
> $$
>
> Here $(f_x,f_y)$ are focal lengths in pixels, $(c_x,c_y)$ is the principal point, $s$ is skew (usually ≈ 0), $\mathbf{R}$ is the world-to-camera rotation, and $\mathbf{t}$ is the translation. The symbol $\sim$ means equality up to a nonzero scalar: projection discards depth along the ray. Back-projecting a pixel with $\mathbf{K}^{-1}$ returns a ray direction, not a distance. Homogeneous transforms compose as $4\times4$ rotation-plus-translation matrices in $SE(3)$, so frame chains (world → house → camera) are ordinary matrix products. *(Working use at Tier 3; formal projective-space treatment is Tier 4 reference; matrix details beyond the briefing are model/inferred.)*
>
> **2. Calibration and undistortion.** Real lenses depart from an ideal pinhole. In the radial model, a point at radius $r$ from the principal point is observed near
>
> $$
> r_{\text{obs}} \approx r\bigl(1 + k_1 r^2 + k_2 r^4 + \cdots\bigr).
> $$
>
> Near the frame borders $r$ is large, so radial distortion bows straight lines that should remain straight—this is why a straight roof edge can curve slightly near the image edge. Tangential terms $p_1,p_2$ and the full Brown–Conrady polynomial are Tier 4 reference / model. **Zhang's calibration workflow**: photograph a planar checkerboard at several tilts and positions covering the frame, detect grid corners to subpixel accuracy, compute each view's plane-to-image homography, impose the resulting constraints on $\mathbf{K}$ across multiple orientations, then solve each view's extrinsics and estimate radial distortion coefficients. Validate with reprojection residuals across the image, then **undistort** the image (or map detected points through the inverse distortion model) before line, vanishing-point, or homography geometry. Calibration fixes $\mathbf{K}$ and lens warp; it supplies neither depth nor scene scale.
>
> **3. Single-view geometry: vanishing points, horizon, Manhattan world.** Parallel 3D lines project to image lines that meet at a vanishing point $\mathbf{v}$ (for a 3D direction $\mathbf{d}$, $\mathbf{v} \sim \mathbf{K}\mathbf{R}\mathbf{d}$: model/inferred). Under the **Manhattan-world** assumption, the building has three mutually orthogonal dominant direction families—two horizontal, one vertical. Two horizontal vanishing points determine the horizon (vanishing line); the vertical family gives gravity and vertical walls. Applied Tier 3 pipeline: run a line-segment detector (**LSD**) on the undistorted image, then cluster segments by candidate vanishing points (voting/RANSAC or EM over supporting lines; a segment supports a VP when its line passes near it—model/inferred). Clustered families separate facade verticals, eaves/horizontals, and roof-slope edge directions. Edge case: a 45° bay wall, a skewed wing, or a tilted camera introduces or mixes direction families, so a naive three-VP Manhattan fit can assign segments to the wrong family and bias the horizon.
>
> **4. Planar homography and facade rectification.** For points on a single 3D plane, image coordinates in two views—or between the metric plane and its image—are related by a $3\times3$ homography $\tilde{\mathbf{x}}' \sim \mathbf{H}\tilde{\mathbf{x}}$. Four point correspondences (no three collinear; or four lines, no three concurrent) determine $\mathbf{H}$ up to scale (model/inferred). A flat facade such as the garage wall is a plane: the four corners of a known planar rectangle such as the 16'×7' garage door give $\mathbf{H}$, and warping by $\mathbf{H}^{-1}$ produces a fronto-parallel rectified view of that wall. A homography preserves straight lines, incidence, and projective invariants such as the **cross-ratio** $(A,B;C,D)$ of four collinear points, but not general lengths, angles, or areas. With calibrated $\mathbf{K}$ plus four corners of a known metric rectangle, homography decomposition/PnP recovers the metric pose of *that plane* relative to the camera and supports metric rectification on it (model/inferred; planar PnP has a two-pose reflection ambiguity resolved by visibility/cheirality or extra points). Off that plane, the same homography is the wrong map.
>
> **5. Monocular scale ambiguity and reference-object anchoring.** Projection is invariant under global scaling: replace every 3D point $\mathbf{X}$ and camera translation $\mathbf{t}$ by $\lambda\mathbf{X}$ and $\lambda\mathbf{t}$ for any $\lambda > 0$, and every pixel is unchanged. That is why pure monocular imagery cannot yield absolute area without an external metric reference (a known object, GPS/RTK, LiDAR, or a calibrated baseline). A known object such as the 16'×7' garage door breaks the scale symmetry and anchors the pose of the wall plane it lies on; with calibrated $\mathbf{K}$, its four corners recover that plane's metric pose and scale. It does **not** by itself determine the depth of points off that plane: a pixel on a roof slope is still only a ray, and its 3D location depends on an assumed roof-plane orientation/slope/ridge constraint, not on measurement. If the reference lies on a different parallel or recessed plane, it fixes that plane's scale/pose but leaves the depth offset to the facade unknown unless another constraint (known offset, shared ground/wall intersection, common edge, coplanar feature, or a second view) ties the planes together.
>
> **6. Back to the front-elevation house photo.** The briefing's two images share one camera viewpoint—the second is a material-swap render overlay of the first, not a stereo pair—so they provide zero stereo baseline. With one calibrated, undistorted front-elevation photo plus a known 16'×7' garage door (or 36"×80" front door) on the front wall:
>
> - **What can be inferred (with assumptions stated; applied synthesis, mechanism details model/inferred):** the metric scale and pose of the wall plane containing the door, and metric measurements of features coplanar with that wall (door, windows, siding layout in the rectified facade); vanishing directions and the horizon under Manhattan-world assumptions; direction families of visible roof edges/planes from vanishing-point clustering; and, with calibrated intrinsics plus orthogonality/architectural constraints, constrained relative orientations or slopes of visible roof planes. Corner/line localization error and assumption violations bound the accuracy.
> - **What cannot be inferred:** metric roof-facet area from this single view alone. Roof facets are tilted planes off the anchored wall plane: each roof pixel is a ray whose depth off that plane is not fixed by one view, and a plane homography warps off-plane surfaces projectively—preserving incidence/cross-ratios but not lengths or areas. Steep surfaces are foreshortened, so pixel-area counting underestimates them. Worse, the briefing notes roughly 60–75% of the roof—the entire rear slope, side overhangs, and ridge depth behind the tall front gables—is physically hidden; no light from those surfaces reached the sensor, so no single-photo method can measure them. A generative prior guess is not a measurement. That is why single-view heuristic estimates carry 10–30%+ error and are ballpark-only, never for material ordering (syllabus claims), while multi-angle aerial targets ~1–2% and ground multi-view ~2–5%.
>
> **What we will work on in T1.** Key positions: calibrating $\mathbf{K}$/distortion and undistorting before geometry; LSD + vanishing-point clustering and horizon estimation with their Manhattan assumption; planar homography rectification of a flat facade and what it preserves/omits; projective invariants vs Euclidean measurements; and how a known door anchors one plane while leaving roof area and hidden slopes underdetermined. These rays, undistorted pixels, and scale constraints then feed T2's multi-view depth, T3's global optimization and metric fusion, T4's planar roof fitting, and T5's takeoff and error analysis.
>
> > [!quote]- Sources
> > - [[sources/roof-measurement/syllabus#3. The 2D-to-3D Problem: Coarse Picture & Progressive Syllabus|Syllabus §3]] — Modules 1–2 framing, coarse "shadow-casting / Pisa trap" model, and Tier 3 techniques
> > - [[sources/roof-measurement/syllabus#Coarse-to-Fine Learning Syllabus: From Pixels to Metric 3D Roofs|Syllabus §3 module table]] — Modules 1–2 Tier 1–4 entries (pinhole model, distortion, Zhang/checkerboards, LSD, VP clustering, homography, cross-ratios, $\mathbf{x}\sim\mathbf{K}[\mathbf{R}\mid\mathbf{t}]\mathbf{X}$)
> > - [[sources/roof-measurement/syllabus#0. Framing: two photos, one viewpoint|Syllabus §0]] — same-viewpoint photos; hidden rear/side roof fraction; single photo cannot be a binding measurement
> > - [[sources/roof-measurement/syllabus#2. What Goes Into Measuring This Roof Effectively|Syllabus §2]] — foreshortening and self-occlusion traps, reference-object scaling, 6-stage pipeline
> > - [[sources/roof-measurement/syllabus#Capture Strategies Compared|Syllabus §2 capture table]] — single-view heuristic 10–30%+ vs ground multi-view ~2–5% vs aerial ~1–2%
> > - [[sources/roof-measurement/syllabus#Fundamentally Unsolvable (Physical & Information-Theoretic Walls)|Syllabus §4 unsolvable walls]] — hard occlusion, pure monocular scale invariance, sub-surface blindness
> > - [[sources/roof-measurement/syllabus#Partially Solvable / Active Frontier (Hard Engineering & AI)|Syllabus §4 active frontier]] — textureless/reflective surfaces, complex roofs, sparse-view prior error tail

> [!note]- 02:59 · check · T1 cameras & single-view geometry
> <!-- item:q-b51c66c2 kind:check -->
>
> *(Superseded 2026-12-17: learner asked to climb Tier 1 → Tier 2 → Tier 3; not graded.)*
>
> **T1 · Single-view audit (Tier 3 check)**
>
> One calibrated, undistorted front-elevation photo shows the twin-gable house, with a garage door known to be **16'×7'** lying on the front facade plane. A colleague proposes a measurement pipeline:
>
> 1. detect line segments (LSD) and cluster vanishing points to estimate the horizon;
> 2. compute a planar homography from the four garage-door corners and rectify the front facade;
> 3. trace every visible roof-facet outline on the rectified facade, sum the facet areas, and convert pixels to square feet using the garage door (16'×7') as the scale anchor.
>
> **A. Prediction with reasoning.** State what this pipeline can recover metric-correctly from the single view and why it still cannot produce metric roof-facet area—even with a calibrated camera and the 16'×7' anchor. Name the geometric reason and the visibility/occlusion issue.
>
> **B. Edge case.** Suppose the colleague skips undistortion and runs LSD + vanishing-point clustering directly on raw pixels; roof edges bow slightly near the frame borders. Predict how this error propagates into the horizon/vanishing-point estimate and the facade rectification, and give the fix.
>
> **C. Contrasting case.** Suppose instead the only known object is the 36"×80" front door, and it sits on a recessed porch wall set back from the front facade plane. Predict how far the metric anchor propagates, why using that door's four corners to rectify the front facade fails, and what additional datum or condition would restore metric measurement of the facade.
>
> ### Your answer
> <!-- answer:q-b51c66c2 -->
> A:
> B:
> C:

> [!note]- 03:10 · orientation · T1 cameras & single-view geometry (Tier 1–2)
> <!-- item:orientation-t1-tier12-001 kind:orientation -->
>
> **T1 · Cameras & single-view geometry — Tier 1 & Tier 2 orientation**
>
> Where this sits: T1 is the first link in the T1 → T2 → T3 → T4 → T5 chain. T1 explains how a photo turns 3D space into pixels and what one view can—and cannot—tell you; later territories add more views (T2), global optimization and dense geometry (T3), roof-facet modeling (T4), and metric takeoffs (T5).
>
> - **R0 gist:** A camera maps 3D points to 2D pixels by pinhole projection, so a single photo loses depth and absolute scale.
> - **R1 intuition:** Each pixel corresponds to a viewing ray; the house could sit anywhere along it. Calibration and scene assumptions help recover proportions and flat-wall geometry, but a lone front photo needs a known real-world size to speak in feet, and it still never sees hidden surfaces.
>
> ### Tier 1 — Pop-science intuition
>
> - Light passing through a tiny pinhole paints an **upside-down, flattened picture** on the back wall/sensor.
> - **3D reconstruction is reverse-engineering the puppet:** every pixel is a ray with an unknown depth—the house could be anywhere along that ray.
> - Parallel lines such as **train tracks meet at the horizon/vanishing points**; they reveal orientation, not absolute size.
> - **Leaning Tower of Pisa trap:** a giant building far away and a tiny miniature close up can project to the same pixels. Without a ruler in the scene, proportions can look right while square footage is unidentifiable.
> - **Foreshortening:** steep roof slopes are compressed in the 2D image. Counting raw pixel area badly underestimates true sloped area and biases shallow vs. steep facets differently.
> - **Hidden surfaces never reach the sensor:** in the example, roughly 60–75% of the roof—the rear slope, side overhangs, and upper ridge depth behind the steep front gables—is blocked from a single front viewpoint, so one photo contains no shape information for it.
>
> ### Tier 2 — Conceptual vision (how systems work)
>
> - **Pinhole camera model:** the image depends on **focal length** (how strongly the lens projects rays), the **principal point** (where the optical axis meets the image plane), and camera pose relative to the scene. Light notation preview: calibration bundles these as intrinsics `K` and extrinsics `R|t`; Tier 3 will formalize them.
> - **Radial lens warping:** real lenses bend rays unevenly near the edges, so straight roof edges bow slightly near photo borders. **Calibration/undistortion**—conceptually, photographing a checkerboard in many poses and solving for the lens/camera parameters (Zhang's method)—lets software unwarp the image so straight lines are straight again. *(Explanatory details: model/inferred beyond the briefing headings.)*
> - **Vanishing points and horizon lines:** parallel 3D lines converge to a shared vanishing point; vanishing points of horizontal directions lie on the horizon. With **Manhattan-world assumptions**—walls vertical and dominant orthogonal building directions—these cues estimate scene orientation and help rectify planes. *(Model/inferred.)*
> - **Reference-object scaling:** a known object acts as a ruler. A standard **16'×7' garage door** or **36"×80" front door** can turn pixel distances on its plane into feet, assuming its true dimensions are known. *(Syllabus §2; model for how the scale factor is applied.)*
> - **Planar homography / facade rectification:** a flat plane (a wall) maps to another flat plane in a way that preserves straight lines and incidence, letting software warp a slanted facade into a front-on view. It does **not** preserve lengths or areas for surfaces off that plane, and sloped roof facets lie on different planes. *(Model/inferred; the homography `H` is previewed for Tier 3.)*
> - **Single-view limit:** one front photo plus a known door can scale and rectify **its wall plane** (if the door lies on that plane), but it cannot supply trustworthy metric **roof-facet areas** or **hidden slopes**—the roof planes are tilted out of the wall plane and much of the roof is occluded. A second viewpoint, depth sensor, or other metric data changes the problem (T2 onward).
>
> **Coming next (Tier 3 preview):** we will formalize the camera projection `K[R|t]`, automatic line-segment detection (LSD) and vanishing-point clustering, and planar homography matrices `H`—after the conceptual base is solid.
>
> > [!quote]- Sources
> > - [[sources/roof-measurement/syllabus#0. Framing: two photos, one viewpoint|Syllabus §0]] — two photos, one viewpoint; 60–75% hidden roof; no metric scale anchor
> > - [[sources/roof-measurement/syllabus#The 6-Stage Measurement Pipeline|Syllabus §2]] — calibration and scale anchors
> > - [[sources/roof-measurement/syllabus#The Coarse ("Pop-Science") Mental Model|Syllabus §3 coarse model]] — pinhole shadow-casting, Pisa scale trap, rays
> > - [[sources/roof-measurement/syllabus#Coarse-to-Fine Learning Syllabus: From Pixels to Metric 3D Roofs|Syllabus §3 modules]] — Modules 1–2 Tier 1/Tier 2/Tier 3 rows
> > - [[sources/roof-measurement/syllabus#Fundamentally Unsolvable (Physical & Information-Theoretic Walls)|Syllabus §4 limits]] — hard occlusion and pure monocular scale unidentifiability

> [!warning]- 🟠 03:10 · check · T1 cameras & single-view geometry (Tier 1–2)
> <!-- item:q-3f8a2c1d kind:check -->
>
> **T1 · Single-view scale & facade check (Tier 1–2)**
>
> A homeowner sends one undistorted front-elevation photo of the twin-gable house and asks for a full metric roof takeoff. The only known reference is a **16'×7'** garage door lying flat in the front wall plane, and the steep front gables hide the rear roof.
>
> **A. Prediction with reasoning.** A helper uses the garage-door corners to rectify the front facade so it appears straight-on, then converts facade pixels to feet using the door. Predict which things on that front wall plane can be trusted as metric and why, then explain why the visible roof facets still lack trustworthy metric sloped areas from this photo alone. Name both the geometric/scale issue and the visibility issue.
>
> **B. Contrasting case.** In the raw photo, the shallow porch roof and the steep upper gable cover roughly similar pixel areas. Predict whether raw 2D pixel-area counting over- or under-estimates each one's true sloped area, name the effect responsible, and state what per-facet information is needed before either can be converted to true area.
>
> **C. Edge case.** Two complications arise: the 16'×7' door actually sits on a recessed porch wall one plane behind the front facade, and most of the roof (the rear slope and upper ridge depth) is hidden behind the front gables. Predict what goes wrong if the door's corners are used to scale/rectify the front facade plane, and predict what no single front photo can recover for the hidden rear roof even if a perfect metric ruler were placed on the front wall.
>
> ### Your answer
> <!-- answer:q-3f8a2c1d -->
> A: Only the doors can be trusted here since they were in the same plane. Roof shingles, and other objects live on another plane, or only a subset of them live on the same plane, and in a manner that makes it useless, or inconvenient to utilize as there would be a further task to figure out which one of them are in the same plane.
> B: Raw 2D pixel area counting will underestimate for the shallower or which is to say very low incline porch roof, and for a much more steeper gable cover, it will much more underestimate too. The issue is there is a compression of the depth, so you get a flat picture as opposed to a slanted picture, and the slanting will always have a higher area than the flat picture. So it will always be the flatter one will always be an underestimate of the true area for all of this and for both, but for the staper one, which is to say that which has a high angle of attack or higher angle of steepness, it will have a much more accurate picture, and for a low steepness or much more shallower grove, it will have a much more much higher underestimate than the other one.
> C: The garage sits behind a or rather the garage door actually sits on the recessed porch. Then the issue is that one direction of depth would be lost. So whatever the amount of recession is from the front facade, that is that is going to be missed missed basically. You can't you can't try to use that anymore for the front facade plane, but for its own plane, you could do it. That's not really relevant. And then even if you were to place a perfect metric ruler, you would not be able to figure out what the rear roof is going to look like because all you have from this direction, you don't even have the ridge depth or the rear slope. So you you don't know how it ends, what it what it looks like, and so on and so forth. So you couldn't do anything with that.
>
> > [!warning] 🟠 Need review — Score 0.55 · partial
> > Right: coplanar wall features can inherit the garage-door scale while off-plane roof facets cannot; raw pixel-area counting underestimates sloped area via viewing-angle compression; the recessed door mis-scales the front facade but still anchors its own plane; and the hidden rear roof is unrecoverable from one view even with a perfect ruler.
> >
> > Wrong/missing: **A** omits the visibility/hard-occlusion limit on the visible roof and the single-view depth/orientation reason. **B** is self-contradictory on steep-vs-shallow foreshortening, ends by assigning the larger underestimate to the shallow porch instead of the steeper upper facet, and omits what per-facet information is needed for true sloped area (pitch/orientation + scale or extra view/depth). **C** is substantively right.
> >
> > Next correction: for each facet, compare its tilt relative to the camera view plane before comparing projected pixel areas, and state the geometric scale/orientation limit and physical occlusion limit separately.

> [!note]- 04:05 · worked-example · T1 foreshortening & single-view limits
> <!-- item:we-t1-001 kind:worked-example -->
>
> **T1 worked example — what raw pixel counting misses**
>
> Take a roof facet with true surface area $A_{\text{true}}$, plane normal $\mathbf{n}$, and a camera viewing ray direction $\mathbf{v}$ (unit vectors). In a pinhole image its projected pixel area is approximately
>
> $$
> A_{\text{proj}} \;\approx\; \frac{f^2}{Z^2}\, A_{\text{true}}\, |\mathbf{n}\cdot\mathbf{v}|
> \;=\; \frac{f^2}{Z^2}\, A_{\text{true}}\cos\beta,
> $$
>
> where $Z$ is distance to the facet, $f$ focal length, and $\beta$ the angle between the facet normal and the viewing ray (equivalently, how edge-on the facet is to the camera). So:
>
> - A face-on facet ($\mathbf{n}\parallel\mathbf{v}$, $\beta=0$) has $A_{\text{proj}}$ close to its true area (scaled by $f^2/Z^2$).
> - A tilted/edge-on facet ($\cos\beta<1$) projects **smaller** than its true area. Raw pixel counting therefore **underestimates** every non-fronto-parallel roof facet; it never overestimates sloped area.
> - **Which facet is underestimated more?** The one whose normal is more oblique to the viewing ray (smaller $|\mathbf{n}\cdot\mathbf{v}|$), not simply the one with fewer pixels. Two facets can occupy similar pixel areas while the more edge-on/steep upper facet has much larger true area. In this front-elevation example, the steep upper facets are the more compressed/grazing ones, so pixel counting underestimates them more than the shallow porch; and their pixel areas cannot be converted to square feet without each facet's 3D orientation/depth (pitch + scale from calibration/depth/known plane, or a second view).
>
> Separately, there are **two independent single-view walls**:
>
> 1. **Geometric wall (scale + orientation):** the garage-door homography is valid only on the wall plane. A roof pixel is a ray whose 3D point depends on an unknown depth/orientation; perspective scale $\propto 1/Z^2$ and tilt $\cos\beta$ differ per facet. Knowing the door's $16'\times7'$ size cannot fix where along its ray a roof corner sits or how that facet is tilted.
> 2. **Physical wall (hard occlusion):** roughly 60–75% of this roof (rear slope, side overhangs, upper ridge depth) is hidden behind the front gables. No photon from those surfaces reaches the camera, so no pixel count, ruler, or better homography can measure them; another viewpoint, prior assumption, or field measurement is required—and a guess is not a measurement.
>
> **Part A correction:** the facade rectification can trust metric dimensions of features coplanar with the front wall plane (door, windows, siding on that plane). It cannot produce metric roof-facet area because (i) roof facets are tilted planes off the anchored wall plane, so each roof pixel is an unscaled ray with unknown depth/plane orientation and foreshortening, and (ii) the visible-facet calculation would still be incomplete: hard occlusion hides the rear slope and overhangs, which contribute zero pixels.
>
> **Part C recap:** the recessed door anchors its own porch plane; using its corners to rectify/scale the front facade mixes two planes and loses the unknown recession offset. Even a perfect metric ruler on the front wall cannot recover hidden rear geometry; you need another viewpoint/depth data or assumptions (and should check them).
>
> > [!quote]- Sources
> > - [[sources/roof-measurement/syllabus#2. What Goes Into Measuring This Roof Effectively|Syllabus §2]] — multi-pitch/foreshortening and self-occlusion traps
> > - [[sources/roof-measurement/syllabus#0. Framing: two photos, one viewpoint|Syllabus §0]] — hidden rear/side roof; no binding measurement from one photo
> > - [[sources/roof-measurement/syllabus#Fundamentally Unsolvable (Physical & Information-Theoretic Walls)|Syllabus §4]] — hard occlusion and monocular scale unidentifiability
> > - [[sources/roof-measurement/syllabus#Coarse-to-Fine Learning Syllabus: From Pixels to Metric 3D Roofs|Syllabus §3]] — foreshortening across differing roof pitches
>
> > [!note] Grading calibration (2026-12-17)
> > The $\cos\beta$ ranking of which facet is more foreshortened was not taught in the T1 Tier 1–2 orientation and was not asked by the prompt; it will not be required or penalized again. The prompt's actual asks for B: both facets are underestimates, the effect is foreshortening/compression, and per-facet 3D orientation/pitch + depth/scale (or a second view) is needed before converting to true area. A's explicit asks remain: geometric/scale reason and visibility/hard-occlusion reason.
>
> > [!note] Learner follow-up & flag (2026-12-17)
> > Learner clarified B's missing per-facet info (depth + orientation/pitch), noted A's "other plane" line covers the geometric/scale issue while the hidden-rear visibility point was stated in C, and self-reported a foreshortening misconception: intuition suggested the steeper facet would be more accurate rather than more underestimated. Flag this misconception for a future active review (T1/T5 foreshortening or due review); do not re-require the untaught ranking in this item.

> [!note]- 05:35 · orientation · T1 cameras & single-view geometry (Tier 3)
> <!-- item:orientation-t1-tier3-001 kind:orientation -->
>
> **T1 · Cameras & single-view geometry — Tier 3 orientation**
>
> Where this sits: Tier 1 gave the physical picture (pinhole rays, the scale trap, foreshortening, hidden roof). Tier 2 gave the conceptual system picture (camera model, lens distortion, vanishing points/horizon/Manhattan assumptions, facade rectification, reference objects). **Tier 3 makes those operational**: the matrix/calibration/line-clustering/rectification pipeline an engineer actually runs, and exactly where a single-view measurement pipeline succeeds or breaks.
>
> ### 1. The projective camera in one matrix
>
> Represent a 3D point as $\tilde{\mathbf{X}} = [X,Y,Z,1]^T$ and a pixel as $\tilde{\mathbf{x}} = [u,v,1]^T$. Projection is
>
> $$
> \tilde{\mathbf{x}} \sim \mathbf{K}\,[\mathbf{R}\mid\mathbf{t}]\,\tilde{\mathbf{X}},
> \qquad
> \mathbf{K} =
> \begin{bmatrix}
> f_x & s & c_x\\
> 0 & f_y & c_y\\
> 0 & 0 & 1
> \end{bmatrix}.
> $$
>
> - $(f_x,f_y)$ are focal lengths in pixels, $(c_x,c_y)$ is the principal point, $s$ is skew (usually ≈ 0). $\mathbf{R}$ and $\mathbf{t}$ are world-to-camera rotation and translation; frame chains compose as $4\times4$ matrices in $SE(3)$.
> - $\sim$ means equal up to a nonzero scale factor: projection throws away depth along the ray. To back-project a pixel, compute $\mathbf{K}^{-1}\tilde{\mathbf{x}}$—you get a **ray direction**, not a distance.
> - **Scale invariance:** replacing every $\mathbf{X}$ and $\mathbf{t}$ by $\lambda\mathbf{X}$ and $\lambda\mathbf{t}$ ($\lambda>0$) leaves every pixel unchanged. That is the algebra behind the Pisa trap: one view fixes shape proportions at best, never absolute size without an external metric anchor.
>
> ### 2. Calibration and undistortion workflow
>
> - Real lenses bend rays unevenly. In the radial model, a point at radius $r$ from the principal point is observed near
>
> $$
> r_{\text{obs}} \approx r\,(1 + k_1 r^2 + k_2 r^4 + \cdots),
> $$
>
>   with tangential terms $p_1,p_2$ and the full Brown–Conrady polynomial as Tier 4/reference. Near frame borders $r$ is large, so straight roof edges can bow.
> - **Zhang's checkerboard workflow:** photograph a planar checkerboard at several tilts/positions covering the frame → detect corners to subpixel accuracy → compute each view's plane-to-image homography → impose constraints on $\mathbf{K}$ across views → solve extrinsics and distortion coefficients → check reprojection residuals across the image.
> - **Practical rule:** undistort the image or map detected points through the inverse distortion model **before** LSD/vanishing-point/homography geometry. Validate with residuals; calibration fixes $\mathbf{K}$ and lens warp, but supplies neither depth nor metric scene scale.
>
> ### 3. From line segments to vanishing points and horizon
>
> - Run a **line-segment detector (LSD)** on the undistorted image. Each segment gives an image line $\boldsymbol{\ell}=(a,b,c)$; parallel 3D lines converge to a vanishing point $\mathbf{v}$ where supporting lines meet. For a 3D direction $\mathbf{d}$, $\mathbf{v}\sim\mathbf{K}\mathbf{R}\mathbf{d}$.
> - **Applied Tier 3 clustering:** hypothesize candidate vanishing points, score how many segments support them (angular/line-distance residual), and refine with RANSAC/EM/voting. Under a **Manhattan world** (three mutually orthogonal building directions), two horizontal vanishing points determine the horizon line $\boldsymbol{\ell}_\infty = \mathbf{v}_1 \times \mathbf{v}_2$; the vertical family gives gravity and vertical walls.
> - **Pitfalls:** bay walls/skewed wings add extra direction families; a tilted camera mixes vertical/horizontal families; short/noisy segments and residual lens bow bias the clusters. A naive three-VP fit can assign lines to the wrong family and tilt the horizon.
>
> ### 4. Planar homography and facade rectification
>
> - For points on a single 3D plane, $\tilde{\mathbf{x}}' \sim \mathbf{H}\tilde{\mathbf{x}}$ with a $3\times3$ homography $\mathbf{H}$ (8 degrees of freedom). Four point correspondences (no three collinear) solve $\mathbf{H}$ via the Direct Linear Transform (DLT/SVD); four lines work too if no three are concurrent.
> - **Facade rectification:** take the four corners of the known $16'\times7'$ garage door rectangle on the front wall plane → map them to a fronto-parallel rectangle (or combine with calibrated $\mathbf{K}$ and homography decomposition/PnP to recover that plane's metric pose) → warp by $\mathbf{H}^{-1}$ to get a rectified facade. With calibrated $\mathbf{K}$, planar PnP has a two-pose reflection ambiguity resolved by cheirality/visibility or extra points.
> - **What $\mathbf{H}$ preserves vs destroys:** straight lines, incidence, and projective invariants (e.g., cross-ratio) survive; general lengths, angles, and **areas do not**. A homography computed for the wall plane is valid only for points on that plane—using it to warp an off-plane roof facet introduces bias.
>
> ### 5. The applied single-view audit: where the pipeline succeeds and fails
>
> With one calibrated, undistorted front-elevation photo plus the $16'\times7'$ garage door lying on the front wall plane:
>
> - **Recoverable metric-correctly on that plane:** door/window dimensions, siding spacing, and other features coplanar with the anchored wall after rectification; vanishing directions and the horizon under Manhattan assumptions; direction families of visible roof edges from the VP clusters.
> - **Why roof-facet area still fails:** roof facets are tilted planes **off** the anchored wall plane. Each roof pixel is a ray with unknown depth and plane orientation; metric scale varies with depth ($\propto 1/Z^2$) and tilt ($\cos\beta$ foreshortening), so summing rectified-facade pixels cannot yield true sloped area. Separately, **hard occlusion** hides roughly 60–75% of this roof (rear slope, side overhangs, ridge depth) behind the front gables—those surfaces send no photons to the sensor, so no ruler or better homography can recover them.
> - **Edge case—skipping undistortion:** LSD + VP clustering on bowed raw pixels fits wrong lines, biases VP intersections/horizon, and propagates into a distorted homography and facade warp. Fix: calibrate, undistort image/points, validate reprojection residuals before geometry.
> - **Contrasting case—recessed porch door:** the door anchors the porch plane, not the front facade plane one step back. Using its four corners to rectify/scale the front facade mixes two planes and drops the unknown recession offset; you need an additional datum (known offset, shared edge/ground intersection, coplanar feature, or a second view) to relate the planes and restore metric measurement of the facade.
>
> **Checklist for the T1 Tier 3 prompt:** calibration → undistort → LSD/VP/horizon; homography only on its own plane; anchor scale on its plane; per-facet orientation/depth or a second view for roof areas; hard occlusion is not recoverable from one view. Tier 4 derivations stay reference-only unless needed.
>
> > [!quote]- Sources
> > - [[sources/roof-measurement/syllabus#3. The 2D-to-3D Problem: Coarse Picture & Progressive Syllabus|Syllabus §3]] — Modules 1–2 Tier 3 techniques and coarse mental model
> > - [[sources/roof-measurement/syllabus#Coarse-to-Fine Learning Syllabus: From Pixels to Metric 3D Roofs|Syllabus §3 module table]] — K[R|t], Zhang calibration, LSD/VP clustering, homography, cross-ratios
> > - [[sources/roof-measurement/syllabus#2. What Goes Into Measuring This Roof Effectively|Syllabus §2]] — foreshortening/self-occlusion traps, reference-object scaling, 6-stage pipeline
> > - [[sources/roof-measurement/syllabus#0. Framing: two photos, one viewpoint|Syllabus §0]] — same-viewpoint photos; hidden roof; no binding metric measurement
> > - [[sources/roof-measurement/syllabus#Fundamentally Unsolvable (Physical & Information-Theoretic Walls)|Syllabus §4]] — hard occlusion and monocular scale invariance
> > - `model`/`inferred` — applied workflow details (DLT/SVD, RANSAC/EM VP clustering, cheirality, residual validation) beyond the briefing text

## 05:20 · check · T1 cameras & single-view geometry (Tier 3)
<!-- item:q-7e037691 kind:check -->

**T1 · Single-view audit (Tier 3 check)**

One calibrated, undistorted front-elevation photo shows the twin-gable house, with a garage door known to be **16'×7'** lying on the front facade plane. A colleague proposes a measurement pipeline:

1. detect line segments (LSD) and cluster vanishing points to estimate the horizon;
2. compute a planar homography from the four garage-door corners and rectify the front facade;
3. trace every visible roof-facet outline on the rectified facade, sum the facet areas, and convert pixels to square feet using the garage door (16'×7') as the scale anchor.

**A. Prediction with reasoning.** State what this pipeline can recover metric-correctly from the single view and why it still cannot produce trustworthy metric roof-facet area—even with a calibrated camera and the 16'×7' anchor. Separate the geometric reason from the visibility/occlusion issue.

**B. Edge case.** Suppose the colleague skips undistortion and runs LSD + vanishing-point clustering directly on raw pixels; roof edges bow slightly near the frame borders. Predict how this error propagates into the horizon/vanishing-point estimate and the facade rectification, and give the fix.

**C. Contrasting case.** Suppose instead the only known object is the 36"×80" front door, and it sits on a recessed porch wall set back from the front facade plane. Predict how far the metric anchor propagates, why using that door's four corners to rectify/scale the front facade fails, and what additional datum or condition would restore metric measurement of the facade.

### Your answer
<!-- answer:q-7e037691 -->
A:
B:
C:
