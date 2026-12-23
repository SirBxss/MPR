# Joint curvature-effort and curvature-change benchmark

## Question and scope

Stage 1 tested the curvature-change weight with the curvature-effort weight
fixed. Stage 2 asks whether letting both weights vary leads to different
admissible policies or practically meaningful differences in predicted recovery.
It uses the same local-recovery simulator, development training fold, four
signed tasks, tracking anchor, nominal limits, disturbance draws and reporting
score. Both historical discrete replays and Stage 1 remain reproducible.

The panel contains the frozen Stage 1 contexts. The held outing, raw recordings,
and final evaluation data are outside this run. The nine matched arms are zero
disturbance, frame empirical, window empirical, unconditional and conditional
Gaussian, stationary AR, one-state AR, and unconditional and conditional Flow
Matching. The wider thesis comparison requires matched accepted checkpoints and
support for the other candidate variants, including AIOHMM and frozen AR.
Use the [experiment register](mpr_experiment_register.md) for admission
status and preserve the sealed results as the matched development baseline.

## Two-level formulation

The prediction state is \(x=(d,\psi,u_{\text{prev}})\), with lateral error in
metres, heading error in radians and the previous curvature correction in
inverse metres. The control \(u\) is the current curvature correction. Within
each 25-step prediction, the speed \(v\) is fixed and \(h=0.1v\). The updates are
\(d^+=d+h\psi\), \(\psi^+=\psi+hu\), and \(u_{\text{prev}}^+=u\). The reference
is the same interpolated 21-station disturbance. The applied closed-loop
simulation uses each context's observed intervals and speeds.

For a prediction step the native cost sums
\(q_d(d^+-e)^2+q_\psi(\psi^+)^2+w_u u^2+w_{\Delta u}(u-u_{\text{prev}})^2\).
The terminal tracking multiplier stays at four. Stage 2 varies
\(w_u=16384\,2^{z_1}\) and \(w_{\Delta u}=4096\,2^{z_2}\). The declared
box \([-4,4]\times[-2,5]\) uses the historical effort grid's extremal
ratios and the Stage 1 rate bracket. The full Stage 1 slice is \(z_1=0\).
The fixed lateral and heading weights set the inner scale. Multiplying
all four cost weights by one positive constant would preserve the minimizer
and create a redundant direction in a search over all four.

Eliminating the affine state dynamics gives a control Hessian of the form
\(2w_u I+2w_{\Delta u}D^\top D+2M^\top Q M\), with \(D\) a difference
operator and \(M\) the control-to-state map. The effort floor makes it
positive definite throughout the box. Riccati therefore yields a unique
inner solution with positive scalar pivots. The first action is
\(u^*=K(z,v)x+G(z,v)e\). CasADi differentiates this same recursion to give
the two columns of the Jacobian of \((K,G)\). The observed-clock rollout
then propagates state and action sensitivities. In particular,
\(\partial_z u^*=(\partial_z K)x+K\partial_z x+(\partial_z G)e\)
because the bank and scenario set are fixed. Native NumPy control and
rollout code provide independent numerical references. The CasADi graph
supplies sensitivities to the existing planner calculation.

The primary outer objective is the fixed a2 average of dimensionless tracking,
acceleration and jerk. The scales are 0.03 m, 0.003 rad, 3 m/s² and 5 m/s³.
The four tasks and draws are equally weighted, then the sequences within an
outing and the outings. Acceleration is \(v_t^2u_t\) and jerk uses the observed
time between successive commands. The paired response is the additional
quadratic cost from the disturbance rollout with zero initial state. For
the symmetric task mean, total equals nominal plus paired. This also explains
why different disturbance laws can agree on the optimum. For fixed weights,
each quadratic paired metric depends on the projected uncentred second moment.

The nominal gates are the same Stage 1 per-outing tracking allowance,
per-task passive-probe recovery ratio and acceleration/jerk envelopes.
Tracking and passive recovery already give smooth inequalities with the
original Stage 1 comparison tolerance. Each absolute peak gate is represented
by all its normalized squared-sample inequalities, so the solver can
differentiate them without differentiating a maximum. Feasible policies must
also pass the native numerical gate independently of solver termination.

## Correspondence with Leon's work

The successive forward solves and differentiation of a composed outer loss
follow the approach in the affine IOC reference implementation. The outer
targets differ. IOC fits a demonstrated trajectory, while Stage 2 evaluates
the specified a2 recovery performance under fixed perception draws. Greiser
et al.'s lane-keeping study uses a desired driving cost independent of the
candidate inner weights, with explicit reference curvature and its
derivatives. It uses a four-state affine model, curvature acceleration as
the input, hard inner input bounds, OSQP and differential evolution. Stage 2
uses the native unconstrained three-state inner model and explicit **outer**
nominal constraints. An active hard inner input constraint in a future
extension would require a constrained solve and a new sensitivity analysis.
The complete state, input and cost mapping is in the Stage 1 protocol.
See [Stage 1](a2_continuous_rate.md), [Greiser et al., 2025](https://doi.org/10.1016/j.ifacol.2025.12.056),
and [Molloy et al., 2022, Chapter 3](https://doi.org/10.1007/978-3-030-93317-3_3).

## Reproducible run

1. Verify the sealed Stage 1 source, fold, model states, draw hashes and both
   historical grid parity checks. Replay the full native Stage 1 search
   exactly. Check every archived slice point, both responses and both draw
   prefixes with the joint evaluator to absolute and relative tolerances
   of \(10^{-10}\). Compare nominal margins and gate decisions as well.
2. Verify both derivatives of each normalized objective component and every
   smooth constraint row against central differences in log coordinates.
   The set includes the default, two off-slice points and all distinct
   Stage 1 selected points. The step
   is \(10^{-5}\), absolute tolerance \(10^{-8}\) and relative tolerance
   \(5\times10^{-5}\). At the same points compare the individual draw
   components, nominal margins and gate decisions with the native NumPy
   rollout using the Stage 1 slice tolerances.
3. Map the declared box at 0.25-octave resolution and add 64 seeded scrambled
   Sobol points. Keep all losses and nominal gates, including the failing
   cells. Bisect each sampled mesh edge with a gate transition to a
   \(10^{-5}\)-octave bracket. Save connected sampled feasible regions,
   nearby failures, sampled local minima, 2% regions, and edges with
   relative slope below 0.1% per octave. A two-axis mixed finite difference
   measures local interaction on feasible cells. The nested coarser mesh
   and 32-draw prefix show resolution sensitivity. Narrow unsampled
   basins and disconnected regions are possible at any finite resolution.
4. Refine each arm's primary 64-draw loss using SLSQP, seeded at its
   Stage 1 policy and up to three separated good points including sampled
   feasible-component leaders. A positive scale based on the seed's loss
   improves the stopping criterion without changing the optimum. Substitute
   the Riccati solution and use exact objective and nonlinear inequality
   derivatives in the two-dimensional outer problem. The peak working set
   adds violating rows as needed. If a local proposal fails the complete
   smooth-path gate, bisect the segment to its feasible start and retain
   the passing side. Recheck candidate feasibility with the native rollout
   when selecting from the pool. Repeat refinement of the best observed
   proposal at a tighter solver tolerance. Record both trajectories, nominal
   margins, active gates and box edges. Report nearby smooth-path gate failures
   from the eight neighboring points within \(2\times10^{-5}\) octaves, clipped
   to the declared box. Compare every selected coordinate against the native
   draw-level scores and nominal gates before sealing.
   This is a finite search and local constrained refinement. See the
   [SciPy SLSQP](https://docs.scipy.org/doc/scipy/reference/optimize.minimize-slsqp.html)
   and [CasADi](https://web.casadi.org/docs/) documentation.
5. After freezing the joint choices and verifying their native parity receipt,
   reproduce the Stage 1 independent bank and comparison exactly. Score the
   frozen Stage 2 and Stage 1 policies with
   that bank using matched draws within each law. Compare all policies on
   the common window sampler, including directly against its selected
   policy. The 2% band is a descriptive benchmark. A mean plus or minus
   two Monte Carlo standard errors quantifies uncertainty conditional on this
   panel and sampler. Exact window replay and training-fold membership
   continue to limit generalization. These outputs do not establish
   equivalence across outings, data efficiency, or vehicle performance.

## Reading the diagnostics

| Diagnostic flag | Declared rule |
| --- | --- |
| `coarse_scan_unresolved` | The 0.5-octave mesh supplies no feasible choice or its choice differs from the selected point by more than 0.5 octave on either axis. |
| `draw_prefix_unresolved` | The 32-draw choice among the feasible saved candidates differs by more than 0.5 octave on either axis. |
| `solver_tolerance_sensitive` | Tightening the local solver tolerance moves the top refinement by more than \(10^{-5}\) octave on either axis. Read its loss change alongside the movement. |
| `wide_near_best_region` | The feasible mesh points within 2% of the best observed primary loss span more than one octave on either axis. |
| `near_best_region_unresolved_on_mesh` | The sampled feasible mesh contains no point inside that 2% band. |

A box edge indicates a bracket-limited result. Report named box edges, active
nominal gates and nearby failures for each arm. The gain on the selection bank
is an in-sample diagnostic because the Stage 1 policy is an admissible fallback.
Read gains on the independent draws with their paired Monte Carlo standard
errors. The common empirical-window comparison is a development diagnostic
and can replay the context's own window. Its use of the training panel limits
inference to this setting.

The frozen-reader CI job installs and imports the pinned CasADi and SciPy
solvers before running the suite. Run the focused owner checks with these
solvers before processing archived inputs.

The seal records source and solver versions, previous pins, both draw
prefixes, timings and finite-resolution diagnostics. Failed receipts and
the Stage 1 run directory remain evidence. Any follow-on held or
training-budget study needs its own declared target, grouped uncertainty
and acceptance rule.
