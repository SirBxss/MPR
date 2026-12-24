# Matched calibration budgets on independent observed outings

## Question and calibration design

Can one-state AR select a controller with the observed tuning quality of
five-outing intact empirical windows using one or three labelled outings?
Both methods receive the same labelled outings for each composition. The
earlier rate-only pilot fixed those five calibration outings and demonstrated
decision ties on a consulted development audit. Stage 2 identified distinct
joint-weight regimes on development simulations. This comparison uses the
archived Stage 2 geometry and a2 controller with physical outings reserved
for independent observed evaluation.

One-state AR was the pilot's learned arm because the repeated-budget
workflow can refit it from each whole-outing subset and because its Stage 2
policy matched the intact-window policy on the shared simulation bank.
The completed selection receipt covers the two prespecified methods.
PR #75 used the study's shared holdout claim for its paired planner
comparison. Treat this protocol as the record of the original pilot.
The [experiment register](mpr_experiment_register.md) tracks the new
all-model runs, which need matched calibration-only refits and a fresh
independent cohort for observed validation.

Every singleton, triplet and full subset of the original five calibration
outings is included. This gives five, ten and one compositions. Both methods
select on the same supported intersection of the original Stage 2 contexts.
Only covariates and retained clocks are used to construct the intersection.
Each context requires an intact donor window from every single calibration
outing at the existing 20 ms per-interval tolerance. The sixth Stage 2
training outing can contribute query covariates. It supplies no calibration
labels. Record discarded contexts, retained source resets, labelled frame
counts and exact empirical self-replays. The cost of the prior Stage 2
development is fixed background to this budget comparison.

Fit the existing conditional Gaussian transform and free-running one-state
AR separately on each subset. Sample intact windows from the same labelled
subset with the existing balanced donor-outing, donor-sequence and
within-sequence-window rule. Use 64 draws and the first 32 as a sensitivity.
Run the same observed-clock affine planner, signed nominal tasks and fixed
normalized a2 loss. Weight draws and tasks equally, then contexts within
each outing and then outings. Keep subset-specific fit failures visible.

## Fixed joint policy catalogue

Freeze a common candidate catalogue before opening calibration labels.
Use the Stage 2 bounds, 0.25-octave mesh, 64 seeded Sobol points and the
original method of refining transitions on mesh edges where feasibility
changes. These are functions of scenario metadata and nominal recovery only.
The tracking anchor is the best of the original nine curvature settings
on the matched panel for each outing. The 20% tracking allowance, passive
probe requirement and acceleration and jerk limits follow a2. Native
checks resolve numerical feasibility at each proposed winner and verify
the frozen full and prefix choice losses. Ties use the a2 numerical
tolerance, default weights if available, then lexicographic log weights.

The fixed catalogue provides the same resolution and policy opportunities
to all budgets. It contains neither an outcome-selected Stage 2 starting
point nor a locally refined controller chosen with the full labelled pool.
The experiment estimates the performance of selection from this catalogue.
Stage 2's controller implementation, boundary results and sealed evidence
remain the predecessor. No differential or optimizer expansion is needed
for the repeated budget comparison.

## Independent evaluation and interval rule

The historical pilot bound the original cohort before calibration
selection. PR #75 scored and consumed both of its holdout outings.
Keep the original lock unchanged at its recorded path for development
replay, with the original selection seals. A new observed study needs a
reviewed cohort and registry amendment to support a fresh prospective
lock. Verify the exclusion of the scored recordings and their linked
groups, and bind the new lock before selection. Follow the
[independence requirements](mpr_experiment_register.md#eligibility-for-a-new-independent-evaluation).

Use the `final_test` physical outings from the new approved lock.
Validate the roster and freeze its size and reporting mode before
accessing calibration labels. Confirm compatible SENSOR EDP versus RLMB
H100 signed residuals, reference quality and independence from all
development efforts. Exclude the accepted seven development archives,
development-reserved recordings, other exposed outcomes and their known
session links. Prior leave-one-out folds and the inner audit retain their
original development roles.

The independently prepared observed-archive handoff presents residual
arrays in the existing numeric archive representation. It pins a producer
receipt, NPZ bytes and conditioned row identities for each locked physical
outing. A custodian attests that the observed outcomes stayed blind to this
study and that the extraction matches the fixed reference and clock policy.
The handoff pins the validated exposure-registry snapshots from the
original experiment registry through the latest checkpoint. Before scoring,
verify their contiguous parent pins, inherited event order and inherited
object identifiers. Check raw development reservations, observed
publications and linked exclusions across those snapshots, and compare
the proposed NPZ hashes with registered archive events. Record the base and
latest checked registry digests in the claim and result. This metadata pass
uses the externally validated snapshot indexes. The custodian confirms the
history is complete through handoff, the raw-to-archive mapping is correct
and the outings are physically independent. Owner outing labels identify
units within the cohort, while development overlap uses raw hashes and
registry linkage flags.

The development-only exporter has a permanent exposure rule. An archive
produced under that rule is ineligible for this handoff. A separate reviewed
custodian extraction is needed when compatible independent archives are
unavailable. The experiment operates on processed residual archives.

The evaluation verifies the selection digest, source, catalogue, exact
trial composition coverage, locked roles, archive identities and reset
metadata before any outcome access. It records an exclusive evaluation
claim before opening any held NPZ, including for its digest and numeric
metadata. Confirm packaging and support through custody before invoking
scoring. Preserve each metadata failure in an indexed receipt and a scoring
failure after the claim in its own receipt. A saved claim represents the
single scoring attempt. The held planner comparison uses that same claim
in the original study directory. Choose the study before either scorer
opens held residuals. [Held planner comparison](a2_held_planner_comparison.md)

Select up to 12 whole sequences per
outing by the established source-order spread rule. Use the same retained
sequences for every frozen policy. Keep every locked outing in the roster.
Unsupported or missing evaluation data stop scoring. Compute observed
recovery loss and separately check nominal gates on each outing, with
its own declared nine-setting nominal tracking anchor. Record the
per-sequence policy scores and archive digests.

For each held outing, average the observed loss for a method and budget
over its calibration compositions. Divide by the observed loss of the
five-outing empirical-window policy on that same outing and subtract one.
The estimand is the equal-outing mean of those fractional changes. Thus
calibration compositions are averaged within outings and the uncertainty
unit is the physical held outing. The inference is conditional on the
five fixed calibration outings, the development query panel and the
frozen policy catalogue. It quantifies held-outing variation for this
comparison. Report the composition contrasts and the same-budget
AR-minus-window comparison as secondary diagnostics.

The predeclared equivalence margin is ±2% relative to the full-budget
window reference. Report a paired Student interval on outing-level relative
differences. The four planned contrasts compare each method at budgets one
and three with the five-outing window policy. The four planned primary
comparisons use one-sided 1.25% bounds from 97.5% two-sided intervals.
This keeps the primary family error within 5%. The secondary directional
labels reuse the same intervals. Inference
uses the approximate independent-outing Student model. With fewer than
five independent held outings the report remains descriptive, including
the interval when at least two are available. Full-budget comparisons
remain descriptive. Five is the minimum for applying the rule. The observed
spread of outing contrasts determines whether intervals are precise enough.
[Equivalence interval convention](https://pmc.ncbi.nlm.nih.gov/articles/PMC5502906/)

Equivalence requires the whole interval inside the margin. A wholly lower
interval demonstrates improvement beyond the margin under the declared
model. Evidence favoring learned calibration efficiency at a smaller
budget requires both AR non-inferiority (upper bound below +2%) and a
window interval whose lower bound exceeds +2% at that same budget. An AR
interval crossing −2% can meet the target when its upper bound remains
below +2%. Complete calibration fits and passing held nominal gates for all
relevant choices and the reference are required. Report both the planned
subset count and the completed count. With a missing fit, the numerical
summary uses the completed subsets and the decision is incomplete.
This study evaluates local simulated recovery on
observed residuals and leaves physical driving performance and cross-stack
transfer open.

## Supplementary development diagnostic

After freezing the primary choices, regenerate the five-outing intact
window bank and the corresponding learned bank if available. Shuffle
complete 21-station profiles across draws independently at each retained
frame after each context's first frame. This preserves the exact empirical
profile distribution at each time index, including its spatial structure
and relation to query covariates. It breaks sample trajectories' temporal
coupling up to finite permutation variability. Eight fixed shuffle seeds
provide descriptive variability on this development bank.

For the archived frame-empirical and window-selected Stage 2 policies,
calculate the quadratic map at each context and project its uncentred
second moment. Decompose the expectation into a time-diagonal contribution,
the cross-time mean term and cross-time centred covariance. Verify the
projected total with a native zero-initial-state rollout and verify that
shuffling preserves the first two contributions. A change in the relative
preference for those policies locates an effect of cross-time structure
on this development panel. It supplies neither an independent causal
interpretation for every law nor a claim about higher moments.

The boundary check keeps the effort of the Stage 2 window policy fixed
and tests the curvature-change floor at 0.5, 0.75, 1, 1.25 and 2 times
the declared floor on development data. The first two points extrapolate
below the Stage 2 box. Report loss and nominal gates at each point. The
screen runs on a separate development-only slice.
