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

One-state AR is the first learned arm because the accepted repeated-budget
workflow can refit it from each whole-outing subset and because its Stage 2
policy matched the intact-window policy on the shared simulation bank.
This result will apply to the two prespecified calibration methods. The
thesis-wide comparison still needs matched support and calibration-only
refits for the remaining model families.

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

Use all `final_test` physical outings of the prospective cohort lock
whose SHA-256 was bound before calibration selection. The original cohort
lock is the default. Another independently accepted prospective lock may be
bound before selection if it defines the evaluation population. Confirm
compatible observed SENSOR EDP versus RLMB H100 signed residuals, reference
quality and independence from all development efforts. The accepted seven
development archives, any development-reserved raw recordings and their
known session links are excluded. Prior leave-one-out folds and the inner
audit retain their original development roles.

The independently prepared observed-archive handoff presents residual
arrays in the existing numeric archive representation. It pins a producer
receipt, NPZ bytes and conditioned row identities for each locked physical
outing. A custodian attests that the observed outcomes stayed blind to this
study and that the extraction matches the fixed reference and clock policy.
The development-only exporter has a permanent exposure rule. An archive
produced under that rule is ineligible for this handoff. A separate reviewed
custodian extraction is needed when compatible independent archives are
unavailable. The experiment operates on processed residual archives.

The evaluation verifies the selection digest, source, catalogue, exact
trial composition coverage, locked roles, archive identities and reset
metadata before any outcome access. It records an exclusive evaluation
claim before the first numeric read. Select up to 12 whole sequences per
outing by the established source-order spread rule. Use the same retained
sequences for every frozen policy. Keep every locked outing in the roster.
Unsupported or missing evaluation data stop scoring. Compute observed
recovery loss and separately check nominal gates on each outing, with
its own declared nine-setting nominal tracking anchor. The evaluation
preserves the held-out residuals for offline local recovery inference.

For each held outing, average the observed loss for a method and budget
over its calibration compositions. Divide by the observed loss of the
five-outing empirical-window policy on that same outing and subtract one.
The estimand is the equal-outing mean of those fractional changes. Thus
calibration compositions are averaged within outings and the uncertainty
unit is the physical held outing. Report the composition contrasts and
the same-budget AR-minus-window comparison as secondary diagnostics.

The predeclared equivalence margin is ±2% relative to the full-budget
window reference. Report a paired Student interval on outing-level relative
differences. The four planned contrasts compare each method at budgets one
and three with the five-outing window policy. The 5% family allocation
gives 97.5% two-sided intervals for the interval-inclusion rules. Inference
uses the approximate independent-outing Student model. With fewer than
five independent held outings the report remains descriptive, including
the interval when at least two are available. Full-budget comparisons
remain descriptive. Five is the minimum for applying the rule. The observed
spread of outing contrasts determines whether intervals are precise enough.
[Equivalence interval convention](https://pmc.ncbi.nlm.nih.gov/articles/PMC5502906/)

Equivalence requires the whole interval inside the margin. A wholly lower
interval demonstrates improvement beyond the margin under the declared
model. Evidence favoring learned calibration efficiency at a smaller
budget requires equivalence or improvement for AR, and an empirical-window
interval entirely above the +2% margin at that same budget. Complete
calibration fits and passing held nominal gates for all relevant choices
and the reference are required. A missing fit remains in the denominator.
Failure to demonstrate equivalence and evidence that a method falls short
are distinct outcomes. This study evaluates local simulated recovery on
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
the declared floor on development data. Report loss and nominal gates at
each point. It is a local slice and does not expand the primary policy
catalogue or use held outcomes.
