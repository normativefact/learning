<!-- GENERATED FROM POSTGRES (study_dev) — DO NOT EDIT BY HAND. Refresh via `uv run python scripts/render_vault_views.py`. -->

# math — Knowledge Map

← [[views/index|All domains]] · [[views/math/progress|Progress]]

## Territories

### 3D Cartesian coordinate frames, vectors, unit normals & dot product (`math:3d-coordinates-vectors`)

- **Status:** `model_only` · **Kind:** `prereq` · **Zoom:** `2` · `external`
- **R0 gist** (`model_only`): Points and directions in 3D space represented by (X, Y, Z) triples, lengths, and projections.
- **R1 intuition** (`model_only`): 3D coordinate axes/handedness, vector length/normalization, and dot product a·b = |a||b|cos(alpha).
- **R2 working** (`model_only`): Constructing a surface unit normal n (|n| = 1) and computing projection factors |n·v|.

### Binary integer linear programs (linear objective + linear constraints) (`math:binary-ilp-optimization`)

- **Status:** `model_only` · **Kind:** `prereq` · **Zoom:** `2` · `external`
- **R0 gist** (`model_only`): Choosing yes/no (0/1) variables to minimize a weighted cost while satisfying hard rules.
- **R1 intuition** (`model_only`): Formulating min c^T x with x_i in {0,1} and linear equality/inequality constraints (e.g. manifold degree 0 or 2).

### Variance, covariance matrices & linear uncertainty propagation (`math:covariance-error-propagation`)

- **Status:** `model_only` · **Kind:** `prereq` · **Zoom:** `2` · `external`
- **R0 gist** (`model_only`): How small input measurement errors combine into output uncertainty.
- **R1 intuition** (`model_only`): Independent errors add in quadrature; linear propagation gives Sigma_y ≈ J Sigma_x J^T.
- **R2 working** (`model_only`): Propagating pixel/pose/scale covariances into pitch, edge-length, and area confidence intervals.

### Homogeneous linear systems (Ax = 0), least squares & SVD (`math:linear-least-squares-svd`)

- **Status:** `model_only` · **Kind:** `prereq` · **Zoom:** `2` · `external`
- **R0 gist** (`model_only`): Finding the best-fit vector when there are more noisy equations than unknowns.
- **R1 intuition** (`model_only`): Minimizing ||Ax - b||^2 or ||Ax||^2 subject to ||x|| = 1.
- **R2 working** (`model_only`): Extracting the smallest-singular-value right singular vector from SVD for DLT, E/F, triangulation, and orthogonal plane fitting.

### 3x3 matrix-vector multiplication, rotations & matrix inverse (`math:matrix-vector-3x3`)

- **Status:** `model_only` · **Kind:** `prereq` · **Zoom:** `2` · `external`
- **R0 gist** (`model_only`): Using a 3x3 table of numbers to transform or rotate a 3D vector.
- **R1 intuition** (`model_only`): Computing Mv = [row1·v, row2·v, row3·v]^T and knowing when M^{-1} undoes M.
- **R2 working** (`model_only`): Applying orthogonal rotation matrices (R^T R = I), rigid transforms RX + t, and K^{-1} back-projection.

### Partial derivatives, gradients, Jacobians & first-order linearization (`math:multivariable-derivatives-jacobian`)

- **Status:** `model_only` · **Kind:** `prereq` · **Zoom:** `2` · `external`
- **R0 gist** (`model_only`): Local linear approximation of a multi-variable function around a point.
- **R1 intuition** (`model_only`): Jacobian matrix J_ij = df_i/dx_j gives f(x + dx) ≈ f(x) + J dx.
- **R2 working** (`model_only`): Building Gauss-Newton / LM normal equations (J^T J) dx = -J^T r.

### Pixel pitch & unit conversion (pixels to metres; focal length in pixels) (`math:pixel-pitch-unit-conversion`)

- **Status:** `model_only` · **Kind:** `prereq` · **Zoom:** `2` · `external`

### Independent-draw probability & RANSAC iteration counts (`math:probability-ransac-outliers`)

- **Status:** `model_only` · **Kind:** `prereq` · **Zoom:** `2` · `external`
- **R0 gist** (`model_only`): Odds of picking an all-clean sample when some fraction of data is corrupted.
- **R1 intuition** (`model_only`): With inlier fraction w and sample size s, an all-inlier draw has probability w^s.
- **R2 working** (`model_only`): Solving 1 - (1 - w^s)^N >= p for iteration count N.

### Right-triangle trigonometry (sin, cos, tan, arctan) (`math:right-triangle-trig-arctan`)

- **Status:** `model_only` · **Kind:** `prereq` · **Zoom:** `2` · `external`
- **R0 gist** (`model_only`): Angles and side ratios of right triangles.
- **R1 intuition** (`model_only`): tan(theta) = rise/run, theta = arctan(rise/run), and reading cos(theta), sin(theta) from a right triangle.
- **R2 working** (`model_only`): Converting roof pitch (rise/run) to tilt angle theta, cos(theta), and sec(theta) = 1/cos(theta).

### Similar triangles & proportional scaling ratios (`math:similar-triangles-ratios`)

- **Status:** `model_only` · **Kind:** `prereq` · **Zoom:** `2` · `external`
- **R0 gist** (`model_only`): Right triangles sharing an angle have equal ratios of corresponding sides.
- **R1 intuition** (`model_only`): Drop perpendiculars to a shared axis to form similar right triangles; scaling all lengths by a common factor leaves side ratios unchanged.

