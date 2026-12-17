# Online Resources — 2D-to-3D Roof Measurement

**Compiled:** 2026-12-17 by research sub-agent via web search, direct page fetches, and metadata checks (arXiv/OpenAlex/publisher pages where available).

**Caveat:** Summaries and verification are web-derived; full texts are not mirrored locally. Links were checked where possible through direct page fetches or HTTP status/PDF checks. Publisher/vendor pages may change over time, and vendor claims below are labeled as vendor-reported rather than independently verified.

**Tier legend:** Tier 1 = core, read deeply; Tier 2 = targeted supporting reference/implementation guide; Tier 3 = specialized, advanced, or context/comparison. This is study priority for this goal, not the vault's syllabus rung labels.

---

## T1 — Cameras & Single-View Geometry

1. **A Flexible New Technique for Camera Calibration** — Zhengyou Zhang (2000; Microsoft Research TR-98-71 / IEEE TPAMI version).
   - **URL:** <https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/tr98-71.pdf>
   - **Coverage:** Classic planar checkerboard calibration method: homography-based closed-form initialization and maximum-likelihood refinement for intrinsics and distortion, with practical accuracy discussion. Pairs with OpenCV's checkerboard workflow.
   - **Tier/use:** Tier 1 — foundational calibration theory behind checkerboard calibration, undistortion, and reprojection-error checks.
   - **Verification:** Verified via HTTP 200 `application/pdf` check; full text not extracted locally.

2. **OpenCV: Camera Calibration (Python tutorial) + calib3d module reference** — OpenCV team (current 4.x docs).
   - **URL:** <https://docs.opencv.org/4.x/dc/dbb/tutorial_py_calibration.html>
   - **Companion reference:** <https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html>
   - **Coverage:** Practical radial/tangential distortion model, chessboard corner detection, `calibrateCamera`, `getOptimalNewCameraMatrix`, `undistort`/`remap`, and reprojection error; the calib3d module page gives the pinhole/projective camera equations and distortion parameterization.
   - **Tier/use:** Tier 1 — immediate implementation reference for calibration, undistortion, and pinhole/projective camera model formulas.
   - **Verification:** Verified via direct page fetch (OpenCV 4.13 docs served from 4.x URLs).

3. **OpenCV: Basic Concepts of the Homography Explained with Code** — OpenCV team (current 4.x docs).
   - **URL:** <https://docs.opencv.org/4.x/d9/dab/tutorial_homography.html>
   - **Coverage:** Planar homography math and DLT estimation; perspective correction/rectification (`findHomography`, `warpPerspective`), pose from coplanar points, and homography decomposition with explicit discussion of scale ambiguity and multiple solutions.
   - **Tier/use:** Tier 1 — core reference for planar roof rectification, camera pose from a known plane, and why planar decomposition is scale-ambiguous.
   - **Verification:** Verified via direct page fetch.

4. **LSD: a Line Segment Detector** — Rafael Grompone von Gioi, Jérémie Jakubowicz, Jean-Michel Morel, Gregory Randall (2012; *Image Processing On Line* 2:35–55).
   - **URL:** <https://www.ipol.im/pub/art/2012/gjmr-lsd/>
   - **Coverage:** Open-access article, PDF, and reference implementation for LSD: linear-time, parameter-light, subpixel line-segment detection with a-contrario false-alarm control. Useful for rooftop/ridge/valley/eave line extraction before vanishing-point or wireframe reasoning.
   - **Tier/use:** Tier 2 — algorithm reference and implementable baseline for line detection on roof imagery.
   - **Verification:** Verified via direct page fetch (IPOL article page lists open PDF and source code).

5. **Single View Metrology** — Antonio Criminisi, Ian Reid, Andrew Zisserman (ICCV 1999; extended IJCV 2000 version).
   - **URL:** <https://ora.ox.ac.uk/objects/uuid:9b99df78-df75-49a9-a1b8-1b38e1b173a8/files/s2r36v057c>
   - **Coverage:** Single-view measurement from vanishing points and vanishing lines/horizon: affine rectification, metric rectification, reference-plane geometry, and recovering height/distance ratios up to a known reference scale. Directly relevant to monocular roof metrology and its scale dependence.
   - **Tier/use:** Tier 1 — core theory for vanishing-point/horizon reasoning, planar rectification, and single-view metric constraints.
   - **Verification:** Verified via HTTP 200 PDF check on Oxford ORA and OpenAlex metadata (ICCV 1999; DOI 10.1109/ICCV.1999.791253).

6. **The Manhattan World Assumption: Regularities in Scene Statistics which Enable Bayesian Inference** — James M. Coughlan, Alan L. Yuille (NIPS 2000).
   - **URL:** <https://proceedings.neurips.cc/paper_files/paper/2000/hash/90e1357833654983612fb05e3ec9148c-Abstract.html>
   - **PDF:** <https://proceedings.neurips.cc/paper_files/paper/2000/file/90e1357833654983612fb05e3ec9148c-Paper.pdf>
   - **Coverage:** Classic formulation of the Manhattan-world prior: city/indoor scenes align to three orthogonal directions, enabling single-image orientation estimation, vanishing-direction inference, and outlier detection; useful as the architectural-prior basis for roof/orthogonality constraints.
   - **Tier/use:** Tier 2 — architectural-prior background for vanishing points, horizon estimation, and regularity constraints in roof fitting.
   - **Verification:** Verified via NeurIPS abstract page fetch and HTTP 200 PDF check.

---

## T2 — Multi-View Depth & Structure-from-Motion

1. **COLMAP Documentation — Tutorial and Key Concepts** — COLMAP Team / Johannes L. Schönberger et al. (current docs, COLMAP 4.3 dev; project since 2016).
   - **URL:** <https://colmap.github.io/tutorial.html>
   - **Companion:** <https://colmap.github.io/concepts.html>
   - **Coverage:** End-to-end SfM/MVS pipeline: feature extraction (SIFT default), exhaustive/sequential/vocabulary/spatial matching, geometric verification, incremental reconstruction and triangulation, bundle adjustment, image undistortion, dense PatchMatch stereo, fusion, and meshing. Includes capture guidance (texture, overlap ≥3 views, varied viewpoints, avoid pure rotation). Notes that reconstruction scale is not metric without external constraints.
   - **Tier/use:** Tier 1 — practical pipeline map and baseline toolchain for multi-view roof reconstruction; also shows where scale anchoring must be added.
   - **Verification:** Verified via direct page fetch.

2. **Structure-from-Motion Revisited** — Johannes L. Schönberger, Jan-Michael Frahm (CVPR 2016).
   - **URL:** <https://demuc.de/papers/schoenberger2016sfm.pdf>
   - **Coverage:** Canonical incremental SfM system paper behind COLMAP: robust feature matching/geometric verification, next-best-view image selection, triangulation, local and global bundle adjustment, and outlier filtering. Explains how camera poses and sparse 3D structure are recovered and optimized at scale.
   - **Tier/use:** Tier 1 — core SfM architecture and algorithmic reference; pairs directly with the COLMAP tutorial.
   - **Verification:** Verified via HTTP 200 PDF check at author site and OpenAlex metadata (CVPR 2016, DOI 10.1109/CVPR.2016.445); full text not extracted locally.

3. **Distinctive Image Features from Scale-Invariant Keypoints (SIFT)** — David G. Lowe (2004; *International Journal of Computer Vision*).
   - **URL:** <https://www.cs.ubc.ca/~lowe/papers/ijcv04.pdf>
   - **Coverage:** Original SIFT paper: scale-space keypoint detection, orientation assignment, 128-D descriptor, matching and ratio-test outlier rejection, and recognition/pose applications. Foundation for classical feature matching and COLMAP's default front end.
   - **Tier/use:** Tier 1 — foundational feature detection/description and ratio-test matching reference.
   - **Verification:** Verified via HTTP 200 PDF check at author site and OpenAlex metadata (IJCV 2004; DOI 10.1023/B:VISI.0000029664.99615.94); full text not extracted locally.

4. **Learned Local Features & Matching: SuperPoint and LightGlue** — Daniel DeTone, Tomasz Malisiewicz, Andrew Rabinovich (SuperPoint, 2018) and Philipp Lindenberger, Paul-Edouard Sarlin, Marc Pollefeys (LightGlue, 2023).
   - **SuperPoint URL:** <https://arxiv.org/abs/1712.07629>
   - **LightGlue URL:** <https://arxiv.org/abs/2306.13643>
   - **Coverage:** SuperPoint: self-supervised, fully convolutional detector/descriptor with Homographic Adaptation for repeatable keypoints. LightGlue: adaptive, fast learned matcher for sparse local features, with public code. Modern alternatives/complements to SIFT + nearest-neighbor matching for difficult roof textures and viewpoint changes.
   - **Tier/use:** Tier 2 — modern learned front-end/matcher options; benchmark against SIFT/COLMAP before adopting.
   - **Verification:** Both verified via direct arXiv abstract-page fetch.

5. **OpenCV: Epipolar Geometry (Python tutorial) + calib3d API reference** — OpenCV team (current 4.x docs).
   - **URL:** <https://docs.opencv.org/4.x/da/de9/tutorial_py_epipolar_geometry.html>
   - **Companion reference:** <https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html>
   - **Coverage:** Epipoles, epipolar lines/constraint, essential and fundamental matrices, SIFT matching + ratio test, `findFundamentalMat` with 8-point/RANSAC-family methods, and epiline visualization. The calib3d reference covers `findEssentialMat` (including Nistér 5-point and RANSAC/USAC methods), pose decomposition, and `triangulatePoints`.
   - **Tier/use:** Tier 1 — practical two-view geometry, robust E/F estimation, 5/8-point methods, and triangulation entry point.
   - **Verification:** Verified via direct page fetch (tutorial) and prior page fetch of calib3d reference.

---

## T3 — Global Optimization & Dense Reconstruction

1. **Bundle Adjustment — A Modern Synthesis** — Bill Triggs, Philip F. McLauchlan, Richard I. Hartley, Andrew W. Fitzgibbon (2000; *Vision Algorithms: Theory and Practice*, LNCS 1883).
   - **URL:** <https://inria.hal.science/inria-00548290v1/file/Triggs-va99.pdf>
   - **Coverage:** Comprehensive BA treatment: nonlinear least-squares formulation, Gauss–Newton/Levenberg–Marquardt, robust cost functions, sparsity and Schur-complement elimination of 3D points, gauge freedom, covariance/error analysis, and practical optimization guidance.
   - **Tier/use:** Tier 1 — core mathematical reference for global pose+structure optimization and uncertainty in SfM.
   - **Verification:** Verified via HTTP 200 PDF check on HAL and OpenAlex metadata (2000; DOI 10.1007/3-540-44480-7_21); full text not extracted locally.

2. **Ceres Solver Documentation — Solving Non-linear Least Squares + Covariance Estimation** — Sameer Agarwal, Keir Miele, and the Ceres Solver Team (v2.2 docs).
   - **URL:** <https://ceres-solver.org/nnls_solving.html>
   - **Companion:** <https://ceres-solver.org/nnls_covariance.html>
   - **Coverage:** Trust-region Levenberg–Marquardt/Dogleg, normal equations, dense/sparse linear solvers, and explicitly derives the bundle-adjustment Schur complement and reduced camera system. The covariance page derives `(JᵀJ)⁻¹`/pseudoinverse covariance, discusses SfM gauge invariance and rank deficiency, and shows block covariance estimation.
   - **Tier/use:** Tier 1/2 — implementation-level optimization reference and practical covariance/uncertainty companion for BA problems.
   - **Verification:** Both pages verified via direct page fetches.

3. **A micro Lie theory for state estimation in robotics** — Joan Solà, Jérémie Deray, Dinesh Atchuthan (2018; revised 2021, arXiv:1812.01537).
   - **URL:** <https://arxiv.org/abs/1812.01537>
   - **Coverage:** Accessible Lie-group primer centered on SO(3)/SE(3): manifold/group operations, exponential/log maps, plus/minus operators, adjoints, Jacobians, and perturbation conventions for estimation. Useful for correctly parameterizing rotations and poses in optimization.
   - **Tier/use:** Tier 1/2 — compact mathematical bridge from introductory calculus to SO(3)/SE(3) optimization in BA/visual-inertial systems.
   - **Verification:** Verified via direct arXiv abstract-page fetch.

4. **Pixelwise View Selection for Unstructured Multi-View Stereo** — Johannes L. Schönberger, Enliang Zheng, Jan-Michael Frahm, Marc Pollefeys (ECCV 2016).
   - **URL:** <https://demuc.de/papers/schoenberger2016mvs.pdf>
   - **Coverage:** COLMAP's dense MVS method: PatchMatch-based depth/normal estimation with pixelwise view selection, multi-view photometric and geometric consistency, and fusion of depth/normal maps into dense point clouds for meshing. Explains how sparse SfM output becomes dense roof geometry.
   - **Tier/use:** Tier 2 — reference for the dense reconstruction stage and its view-selection/visibility assumptions.
   - **Verification:** Verified via HTTP 200 PDF check at author site and OpenAlex metadata (ECCV 2016; DOI 10.1007/978-3-319-46487-9_31); full text not extracted locally.

5. **VINS-Mono: A Robust and Versatile Monocular Visual-Inertial State Estimator** — Tong Qin, Peiliang Li, Shaojie Shen (2018; *IEEE Transactions on Robotics*; arXiv 2017).
   - **URL:** <https://arxiv.org/abs/1708.03852>
   - **Coverage:** Tightly coupled monocular visual-inertial odometry with IMU pre-integration, robust initialization/recovery, nonlinear optimization, loop detection/relocalization, and 4-DOF pose-graph optimization. Illustrates how inertial data supplies metric scale and reduces monocular scale drift.
   - **Tier/use:** Tier 2/3 — VIO reference for metric scale anchoring and visual-inertial capture alternatives; more robotics-oriented than roof-specific.
   - **Verification:** Verified via direct arXiv abstract-page fetch.

6. **Neural Radiance Fields and 3D Gaussian Splatting: NeRF and 3D Gaussian Splatting for Real-Time Radiance Field Rendering** — Ben Mildenhall et al. (NeRF, ECCV 2020) and Bernhard Kerbl, Georgios Kopanas, Thomas Leimkühler, George Drettakis (SIGGRAPH/ACM TOG 2023).
   - **NeRF URL:** <https://arxiv.org/abs/2003.08934>
   - **3DGS URL:** <https://arxiv.org/abs/2308.04079>
   - **Coverage:** NeRF learns a continuous volumetric radiance field from posed images via differentiable volume rendering; 3D Gaussian Splatting represents scenes as optimized anisotropic 3D Gaussians for real-time rendering. Both are modern novel-view/geometry representations that depend on accurate camera poses and do not directly output metric architectural CAD or takeoffs.
   - **Tier/use:** Tier 3 — frontier context and possible visualization/novel-view tools; not a substitute for metric planar reconstruction and takeoff geometry.
   - **Verification:** Both verified via direct arXiv abstract-page fetches.

---

## T4 — Semantic Parsing & Planar Roof Fitting

1. **Masked-attention Mask Transformer for Universal Image Segmentation (Mask2Former)** — Bowen Cheng, Ishan Misra, Alexander G. Schwing, Alexander Kirillov, Rohit Girdhar (CVPR 2022; arXiv 2021).
   - **URL:** <https://arxiv.org/abs/2112.01527>
   - **Coverage:** Unified transformer architecture for panoptic/instance/semantic segmentation using masked attention; strong semantic-segmentation baseline for extracting roof, facade, vegetation, sky, and obstruction masks as preprocessing for planar fitting.
   - **Tier/use:** Tier 2 — current semantic-segmentation model reference; fine-tune/evaluate on roof imagery rather than assuming off-the-shelf labels suffice.
   - **Verification:** Verified via direct arXiv abstract-page fetch.

2. **Segment Anything (SAM)** — Alexander Kirillov et al. (Meta AI, ICCV 2023; arXiv 2023).
   - **URL:** <https://arxiv.org/abs/2304.02643>
   - **Coverage:** Promptable segmentation model trained on SA-1B (1B+ masks) with strong zero-shot mask transfer. Useful for class-agnostic, interactive extraction of individual roof facets/objects; requires prompts or downstream classification and does not by itself assign roof semantics or 3D geometry.
   - **Tier/use:** Tier 2 — interactive/zero-shot mask proposal and annotation accelerator; pair with geometric fitting and validation.
   - **Verification:** Verified via direct arXiv abstract-page fetch.

3. **Point Cloud Library (PCL): Plane Model Segmentation tutorial** — PCL community / official documentation.
   - **URL:** <https://pointclouds.org/documentation/tutorials/planar_segmentation.html>
   - **Companion (PCA normals):** <https://pointclouds.org/documentation/tutorials/normal_estimation.html>
   - **Coverage:** Practical RANSAC plane fitting with `pcl::SACSegmentation` (`SACMODEL_PLANE`), distance threshold/inlier selection, and plane coefficients `ax + by + cz + d = 0`; the normals tutorial covers local PCA-based normal/plane-orientation estimation. Baseline for segmenting dense roof points into planar patches before intersection/topology.
   - **Tier/use:** Tier 2 — implementation reference for RANSAC/PCA plane fitting and outlier-aware planar segmentation.
   - **Verification:** Main tutorial verified via direct page fetch; companion URL verified via HTTP 200 HTML check.

4. **PolyFit: Polygonal Surface Reconstruction from Point Clouds** — Liangliang Nan, Peter Wonka (ICCV 2017).
   - **URL:** <https://openaccess.thecvf.com/content_ICCV_2017/papers/Nan_PolyFit_Polygonal_Surface_ICCV_2017_paper.pdf>
   - **Coverage:** Piecewise-planar reconstruction pipeline: detect planar segments, generate candidate polygonal faces from pairwise plane intersections and point support, then select a compact manifold surface via binary integer linear programming. Core method for converting noisy planar roof points into clean polygonal surfaces.
   - **Tier/use:** Tier 1/2 — core reference for planar roof fitting and binary-ILP face selection; also a baseline for City3D.
   - **Verification:** Verified via HTTP 200 PDF check on CVF Open Access and OpenAlex metadata (ICCV 2017; DOI 10.1109/ICCV.2017.258); full text not extracted locally.

5. **City3D: Large-Scale Building Reconstruction from Airborne LiDAR Point Clouds** — Jin Huang, Jantien Stoter, Ravi Peters, Liangliang Nan (2022; *Remote Sensing* 14(9):2254, open access).
   - **URL:** <https://www.mdpi.com/2072-4292/14/9/2254>
   - **Coverage:** Roof-specific extension of the PolyFit hypothesis-and-selection framework: extracts roof planes, infers missing vertical walls from heightmaps/footprints, enforces architectural regularities (parallelism, collinearity, orthogonality), and adds roof-preference energy plus hard topology constraints (single roof layer, manifold edges, face prior) in binary optimization. Reports RMSE roughly 0.04–0.26 m on selected reconstructed buildings and notes limitations for complex roofs/missing walls.
   - **Tier/use:** Tier 1/2 — strongest bridge from generic planar reconstruction to constrained roof/building reconstruction and topology repair.
   - **Verification:** Verified via direct page fetch (full open-access HTML with abstract, method, results, and limitations).

6. **Roof Wireframe Reconstruction and Straight-Skeleton Roof Extrusion: LoD2 Wireframe Paper + CGAL Straight Skeleton** — Faezeh Soleimani Vostikolaei, Shabnam Jabari (2024; ISPRS Archives) and Fernando Cacciola, Sébastien Loriot, Mael Rouxel-Labbé (CGAL 6.2 docs).
   - **Paper URL:** <https://isprs-archives.copernicus.org/articles/XLVIII-M-4-2024/55/2024/>
   - **CGAL URL:** <https://doc.cgal.org/latest/Straight_skeleton_2/index.html>
   - **Coverage:** The ISPRS paper jointly predicts roof lines and planes from RGB + DSM and assembles 3D building wireframes (reports ~0.2–0.8 m RMSE vs. LiDAR on 1,620 buildings). CGAL documents weighted 2D straight skeletons, polygon offsetting, and straight-skeleton extrusion to a closed roof mesh with a watertight "roof tents" interpretation—useful for footprint-to-roof priors and simplification.
   - **Tier/use:** Tier 2/3 — roof wireframe/topology research plus a robust computational-geometry primitive for straight-skeleton roof generation.
   - **Verification:** ISPRS landing page verified via direct fetch (PDF HTTP 200); CGAL docs verified via direct page fetch.

---

## T5 — Metric Takeoffs, Uncertainty & System Limits

1. **Hover: How to Measure a Roof + Construction Takeoffs** — Hover, Inc. (current vendor educational/product pages).
   - **URL:** <https://hover.to/get-roofing-measurements>
   - **Companion:** <https://hover.to/construction-takeoffs>
   - **Coverage:** Step-by-step takeoff terminology: measure each roof surface (include dormers/penetrations), determine pitch as rise per 12 run, apply pitch factor (e.g., 4/12 → 1.054) to horizontal footprint area, convert to roof squares (100 ft²), and generate material/linear quantities. Takeoff page notes customizable waste and installation preferences and automated material lists. Vendor content; useful for terminology and workflow, not independent accuracy evidence.
   - **Tier/use:** Tier 2 — practical takeoff/pitch/squares/waste-factor orientation and product-workflow context.
   - **Verification:** Both pages verified via direct page fetch.

2. **EagleView: Residential Property Reports + vendor accuracy claim** — EagleView Technologies (current vendor product/home pages).
   - **URL:** <https://www.eagleview.com/product/residential-property-reports-for-construction/>
   - **Companion:** <https://www.eagleview.com/>
   - **Coverage:** Describes commercial aerial roof reports: orthogonal (top-down) and oblique imagery, pitch distribution/diagram, facet count, total roof area in squares, steep-slope waste factor, and total valleys/rakes/eaves/ridges/hips. Company home page claims "98%+ accuracy on property measurements" and 1-inch GSD imagery; these are vendor marketing claims, not an independent benchmark, and should be treated with appropriate skepticism/validation.
   - **Tier/use:** Tier 2/3 — commercial report feature baseline and industry-context comparison; verify claims against independent ground-truth studies.
   - **Verification:** Both pages verified via direct page fetch.

3. **Accuracy of Measurements in Oblique Aerial Images for Urban Environment** — Wojciech Ostrowski (2016; *ISPRS Archives* XLII-2/W2, 79–85, open access).
   - **URL:** <https://isprs-archives.copernicus.org/articles/XLII-2-W2/79/2016/>
   - **Coverage:** Independent photogrammetric accuracy study using 45° oblique five-camera (Maltese-cross) urban image blocks, high overlap and multiple view angles, GPS/INS + ground control points, Pix4D orientation, and RTK check points. Relates measurement accuracy to exterior orientation accuracy and ground sampling distance; supports oblique multi-view capture as a path beyond single-view heuristics.
   - **Tier/use:** Tier 2 — independent evidence on oblique capture geometry and achievable measurement accuracy.
   - **Verification:** Verified via direct ISPRS article-page fetch (abstract, citation, open PDF link).

4. **Plan3D: Viewpoint and Trajectory Optimization for Aerial Multi-View Stereo Reconstruction** — Benjamin Hepp, Matthias Nießner, Otmar Hilliges (2018; *ACM Transactions on Graphics* / arXiv 2017).
   - **URL:** <https://arxiv.org/abs/1705.09314>
   - **Coverage:** Information-gain view/trajectory planning for aerial MVS: volumetric unknown/free/occupied representation, occlusion-aware information gain, flight-time/travel-distance constraints, and collision-free paths. Directly frames occlusion and limited viewpoints as information-theoretic/capture-planning limits on reconstruction completeness.
   - **Tier/use:** Tier 3 — research-level treatment of occlusion, active view planning, and capture-strategy limits.
   - **Verification:** Verified via direct arXiv abstract-page fetch.

5. **JCGM 100:2008 — Guide to the Expression of Uncertainty in Measurement (GUM)** — Joint Committee for Guides in Metrology (JCGM) / BIPM; with supplements (e.g., JCGM 101 Monte Carlo).
   - **URL:** <https://www.bipm.org/en/publications/guides/gum.html>
   - **Coverage:** Authoritative metrology framework for measurement models, combined standard uncertainty, propagation through nonlinear models, expanded uncertainty/coverage intervals, and uncertainty reporting; the BIPM page also links JCGM 101 for Monte Carlo propagation of distributions. Applicable to propagating pixel/calibration/pose/plane-fit/scale uncertainties into roof area, pitch, and linear takeoff bounds.
   - **Tier/use:** Tier 1/2 — standard vocabulary and math for error propagation and confidence/coverage bounds in takeoffs.
   - **Verification:** Verified via direct BIPM page fetch (lists JCGM 100:2008 English/French PDFs and supplements).

---

## Cross-Cutting & Systems/Limits

1. **Computer Vision: Algorithms and Applications, 2nd edition** — Richard Szeliski (2022; free electronic version via author site, publisher purchase also available).
   - **URL:** <https://szeliski.org/Book/>
   - **Coverage:** Broad textbook bridge across pinhole/projective geometry, calibration, single-view geometry, feature matching, epipolar geometry, SfM, bundle adjustment, multi-view stereo, and learning-based vision. Author site offers the 2nd-edition electronic version via a download form (personal-use terms; not a direct hotlink), plus course links and errata.
   - **Tier/use:** Tier 1 — primary broad textbook/reference to anchor T1–T3 concepts and cross-check derivations.
   - **Verification:** Verified via direct author-site page fetch (download form noted; no direct PDF link checked).

2. **CVPR 2017 Tutorial: Large-scale 3D Modeling** — Jan-Michael Frahm, Enrique Dunn, Marc Pollefeys, Jared Heinly, Johannes L. Schönberger (2017).
   - **URL:** <https://demuc.de/tutorials/cvpr2017/>
   - **Coverage:** Slide-based end-to-end systems tutorial covering local features, feature matching, projective and epipolar geometry, absolute pose, robust estimation/model selection, SfM, bundle adjustment, multi-view stereo, depth/normal estimation, fusion, and large-scale reconstruction pipeline design. Good architectural map of how the pieces fit together and where failures/limits enter.
   - **Tier/use:** Tier 2 — systems-level integration view connecting T1–T3 and practical pipeline engineering.
   - **Verification:** Tutorial page verified via direct fetch; linked slide PDFs (e.g., `introduction1.pdf`, `sparse-modeling.pdf`, `dense-modeling.pdf`) verified via HTTP 200 `application/pdf` checks.

---

## Recommended First Additions to Local Sources

Highest-value resources to add to local `sources/` first for Tier 3 study (in approximate order):

1. **Szeliski, *Computer Vision: Algorithms and Applications*, 2nd ed.** — <https://szeliski.org/Book/> — broad backbone across T1–T3 and the whole reconstruction pipeline.
2. **Criminisi, Reid & Zisserman, *Single View Metrology*** — <https://ora.ox.ac.uk/objects/uuid:9b99df78-df75-49a9-a1b8-1b38e1b173a8/files/s2r36v057c> — direct geometry for single-view roof measurement, vanishing points, rectification, and scale dependence.
3. **Zhang, *A Flexible New Technique for Camera Calibration*** — <https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/tr98-71.pdf> — calibration theory matched to checkerboard/undistortion practice.
4. **COLMAP Tutorial** — <https://colmap.github.io/tutorial.html> — practical SfM/MVS pipeline, failure modes, capture constraints, and scale caveats.
5. **Triggs et al., *Bundle Adjustment — A Modern Synthesis*** — <https://inria.hal.science/inria-00548290v1/file/Triggs-va99.pdf> — mathematical core for global optimization, Schur complement, and covariance.
6. **Nan & Wonka, *PolyFit*** — <https://openaccess.thecvf.com/content_ICCV_2017/papers/Nan_PolyFit_Polygonal_Surface_ICCV_2017_paper.pdf> — planar segmentation/plane intersection and binary-ILP polygonal fitting.
7. **Huang et al., *City3D*** — <https://www.mdpi.com/2072-4292/14/9/2254> — roof-specific constraints, wall inference, regularity, and topology-aware binary optimization.
8. **JCGM 100:2008 GUM** — <https://www.bipm.org/en/publications/guides/gum.html> — rigorous framework for propagating measurement uncertainty into area/pitch/linear takeoff confidence bounds.
