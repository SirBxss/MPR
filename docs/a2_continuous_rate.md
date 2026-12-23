# Continuous curvature-change benchmark

This sealed development benchmark uses the original six matched learned
models, a zero-disturbance control and two empirical samplers. The
[experiment register](mpr_experiment_register.md) tracks later coverage
of the remaining variants and the separate observed comparison.

## Question

On the frozen a2 local-recovery task, does continuous search over the
curvature-change weight find a different feasible controller from the fixed
rate grid? Measure its predicted gain and its stability on independent
disturbance draws. A shared solution, an active nominal bound and a flat
region are informative outcomes. This benchmark uses development training
contexts and the existing simulator.

## Planner correspondence

| Quantity | Current MPR a2 | Greiser et al. (2025), equations (1)–(13) |
| --- | --- | --- |
| State | Lateral error `d` in metres, heading error `psi` in radians and previous curvature correction `u_prev` in inverse metres | Lateral offset, vehicle heading, curvature and curvature rate. The desired heading, curvature and curvature rate come from the reference curve |
| Input | Current curvature correction `u` in inverse metres | Curvature acceleration `ddot_kappa` in inverse metres per second squared |
| Prediction model | Frozen speed and 0.1 s prediction step. With `h = v * dt`, update `d_next = d + h * psi`, `psi_next = psi + h * u` and `u_prev_next = u`. The 25-step planning reference is the interpolated lateral residual around the nominal motion | Time-varying affine dynamics with planned velocity in the matrices and estimated reference heading as an additive disturbance. Their experiment used 30 prediction steps at 0.1 s. Propagation and replanning use a transformation between simulation and estimated curve frames |
| Inner state costs | Lateral tracking to the perturbed offset and heading recovery toward zero, both on the next state. The terminal tracking terms are multiplied by four | Quadratic tracking of lateral offset, heading, curvature and curvature rate. The same `beta ** t` decay applies to state terms through step `N` and to input terms through step `N - 1` |
| Inner input costs | Curvature effort `u ** 2` and per-step curvature change `(u - u_prev) ** 2` | Quadratic penalty on curvature acceleration |
| Constraints and forward solve | Affine dynamics and a positive input penalty yield an unconstrained strictly convex LQ tracking solve. Nominal tracking, passive recovery and peak gates constrain the **outer** weight choices | Predicted affine dynamics and explicit lower and upper input bounds. Their experiments used OSQP for the inner convex QP. The numerical bound values and their activity are unspecified |
| Outer loss | A separate, fixed normalized tracking, acceleration and jerk sum on the local error-state rollout. Average across disturbance draws, signed recovery tasks, contexts and outings | A separate fixed desired driving cost evaluating the driven states and inputs relative to the reference used for simulation. They used differential evolution for the outer search |

At constant prediction cadence, the MPR change penalty is proportional to a
finite-difference squared curvature-rate penalty on the **correction**.
The proportionality contains the squared prediction step. Leon's
curvature-rate feature is a state with its own dynamics and reference,
and the additional curvature-acceleration penalty is on the control.
There is no one-to-one identification of the five physical weights from the
four native weights. An equivalent local LQ solve would require matching
coordinates, references, discrete dynamics, penalty timing and admissible
inputs. The five-term implementation belongs in a separate validation stage
with a new matched discrete comparator and an independent condensed QP.
With input bounds inactive, time-varying Riccati can reproduce that affine
LQ calculation. Active bounds require a constrained solve.

Both outer formulations use a fixed desired performance function, independent
of the inner weights being estimated. In MPR the evaluation scales are
0.03 m, 0.003 rad, 3 m/s² and 5 m/s³. The acceleration increment is
`v_t ** 2 * u_t` and jerk is its difference divided by the recorded time
interval. At constant speed the two comfort terms weight squared curvature
correction and its change by speed-dependent factors. At changing speeds the
jerk also contains the effect of the speed change. Leon's outer loss instead
directly observes curvature, its derivatives and their reference targets.
The objectives share the idea of externally specified tracking and comfort
with different coordinates, timing and weights. In a future replication,
declare reference quality, units and an outer cost before observing outcomes.
A2's RLMB-relative recovery, signs, observed clocks and nominal screens
define this development estimand. [Greiser et al., 2025](https://doi.org/10.1016/j.ifacol.2025.12.056)

The paired disturbance loss compares noisy and zero-disturbance rollouts
with identical weights. In the native affine model the response to a
profile sequence is linear at fixed weights and the four sign-symmetric
tasks cancel the nominal cross term in the task mean. Accordingly the
paired quadratic risk depends on the projected uncentred second moment.
A small paired loss can also describe an underreactive controller.
The fixed total driving objective is primary and paired loss is recorded
as a diagnostic. Both use the same nominal gates.

## Run order and evidence

1. **Replay historical rate selections.** Use the sealed PR 64 exposure and
   PR 65 choices, the exact training-only panel, the original sampler seeds
   and each saved one-state AR checkpoint. Recompute both draw prefixes,
   every score component and the chosen grid index for both arms on all 16
   subsets using the full sealed selection grid. Require exact agreement
   with the saved selection records. This replay requires a successful AR
   selection on every subset and stops before opening numeric outing
   archives if the study has a partial set of fits.
2. **Replay original effort grid.** Use the lexicographically first fold
   of the accepted PR 58 result. Reconstruct the original 12 contexts per
   training outing, restore the six fitted states and solver calibrations,
   and require exact array hashes for all eight samplers. Re-run the
   original nine-candidate grid and compare every selection field to its
   sealed predecessor. At the shared rate of 4,096, also check the continuous
   evaluator's 64- and 32-draw macro components and per-training-outing
   nominal tracking against the PR 58 scores to absolute and relative
   tolerance of 1e-12. A mismatch stops the study before scanning.
3. **Freeze the full rate landscape.** Keep the controller, task,
   loss and original-grid nominal tracking anchor. Retain the old frame
   resampler and add the intact-window empirical comparator with the
   established cadence rule and outing/sequence/window weights. Quantify
   exact query replay because the contexts are in the training fold.
   Use the same scenarios for every method and freeze each sampler's 64
   draws at seed 193401 across all rate values. Scan log2 weights from
   10 to 17 with 128 intervals. The replay verifies that the declared grid
   covers each exact historical rate candidate. The 64-interval nested scan
   and the 32-draw prefix diagnose sensitivity.
   Refine observed gate transitions by bisection and detected local
   minima by bounded one-dimensional search. Record binding constraints,
   each sampled total and paired score, infeasible points, feasible
   intervals, local minima, 2% near-best regions and adjacent relative
   slopes below 0.1% per octave. Report interior choices, gate boundaries
   with adjacent failures and margins, and declared bracket edges separately.
   Read the choice as unresolved if the coarse scan or 32-draw prefix
   lacks a choice or differs by more than one coarse step in log2 weight,
   or the span of the sampled 2% near-best regions exceeds one octave.
   Finite resolution limits detection
   of narrow unsampled basins or feasibility gaps. A missing feasible
   grid comparator produces a stopped receipt.
4. **Evaluate frozen choices on fresh draws.** Verify the externally
   recorded landscape digest and parity receipt first. Resample each
   training law with seed 193403. Score only the already frozen primary
   selections on the matched draw bank. Report the paired cost difference
   and its Monte Carlo standard error, and score each policy under the
   common window sampler as a diagnostic. These standard errors quantify
   draw noise on the specified development training panel. The fixed-grid
   choice is the matched Stage 1 baseline on this panel. The historical
   PR 65 choices are reported separately in the parity receipt. Identical
   choices produce a zero difference by construction, including at a
   declared bracket edge where the search beyond that edge is unresolved.
   Zero-disturbance scores have zero draw variance by construction.
   Outing-level generalization requires independent observed outcomes.

The two historical roles are source-specific. PR 65 reproduction uses its
five original calibration outings and reads neither of its outcome archives.
The PR 58 benchmark uses its original six training outings and excludes its
outer held outing before resolving the outcome object path. The earlier
PR 65 development audit outing is in the accepted PR 58 training fold,
so it has a training role here and is ineligible as a Stage 1 holdout.
Report the Stage 1 results separately from the PR 65 and PR 69 audits.
The fitted models and empirical donors come from the training outings.
Both draw banks use that fold’s training contexts. Empirical windows can
replay the context itself and the receipt counts
those cases. Source pins, checkpoints
and training roles are verified before using samples. Reserved final
outings remain outside the experiment.

## Reproduction and follow-up

The owner packet provides the commands, branch, dependencies and expected
source digests. Run `python -m unittest tests.domain.test_a2_continuous_rate
tests.workflows.test_a2_continuous_rate` from the checkout for the focused
synthetic verification. Use the directory from the private run for the
history receipt, landscape, landscape seal and independent draw evaluation.
Preserve partial or failed attempts and launch a fresh directory after
addressing the reported cause. Historical artefacts keep their original
seals and scope.

Stage 2 adds native weight ratios while keeping the evaluation score fixed.
Scale the physical features in declared units, fix one inner weight to
remove the common-scale ambiguity and expand two axes first. Use
seeded box exploration, constraint-aware multistart refinement and
sensitivity checks against independent differences. Stage 3 validates
Leon's separate five-term controller, first with horizon decay fixed at
one and then when varying decay. Test varying speed, affine reference
changes, stage and terminal costs, and both active and inactive input
bounds against a condensed QP.

For a final matched comparison, include unconditional and conditional
Gaussian, stationary AR, one-state and frozen-cap AR variants, corrected
two-state AIOHMM, and unconditional and conditional flow matching, with
zero-disturbance, fixed controller, frame and intact-window controls.
The historical frozen-cap and two-state states use a different cohort.
Their admission requires a split-matched fit, provenance, causal
free-running draws, scope and numerical validity checks. Record any
missing fit or failed check and its reason. Preserve their historical
results with the original grouping. A conditional flow comparison can
reflect both covariates and generated history.

Use repeated matched training budgets and a fixed practical performance
target or two-sided equivalence margin specified before viewing held
outcomes. Share training subset assignments across model arms. Score
frozen decisions against the same observed residuals and nominal recovery
requirements on isolated complete outings. Quantify uncertainty at the
independent-outing level and preserve the dependence from overlapping
training subsets. With too few independent outings, report descriptive
comparisons. Record sample availability, optimizer and fitting cost,
plausible perception shifts and any observed generalization failures.
