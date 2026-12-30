# Successor calibration-budget selection

## Question

Can a learned residual law select a policy that reaches the performance of
full-budget intact empirical windows with fewer labelled outings? The policy
selector uses development labels. The reserved observed outings will later
score all frozen policies on common scenarios.

## Frozen design

- Use every one-, three- and five-outing subset of the original five
  labelled development outings. This gives five, ten and one compositions,
  respectively. The development query panel is shared. The prior audit
  contributes query covariates only.
- Reproduce the accepted 71-context panel, donor-window index, nominal
  tracking anchor and 663-policy catalogue from the historical budget
  receipt. Keep the existing objective, nominal gates, tie break and
  64-draw selection bank with its 32-draw prefix. Require the exact intact
  window draw hash and both historical arms' selections. Compare the full
  loss vectors at absolute and relative tolerances of 1e-10. Save the AR
  draw-hash match separately so that numerical policy parity preserves
  the distinction from bitwise sample equality.
- Refit the reviewed Gaussian, stationary AR, one-state AR, frozen-cap AR
  and Flow Matching recipes on each subset. Each flow uses its training
  subset's Gaussian scales, the same fixed architecture and 100 epochs.
  Both modes run the accepted training-only paired Heun solver screen
  before sampling at 128 steps. Frozen-cap uses the three archived
  restart settings, requires convergence and checks coefficient parity
  against the matched one-state refit.
- Include the zero-disturbance selector, frame resampling, intact
  empirical windows, diagonal Gaussian, shuffled controls and the fixed
  reference controller. Record the two-state AIOHMM as ineligible under
  its sealed qualification and the historical three-state variant as
  unsupported for the matched comparison. Keep every failure with its
  subset, model state and diagnostic evidence where available.
- Use the published successor lock and capture-plan digests. Both
  original consumed outings and the successor roster remain outside
  the calibration labels. Recheck the latest development exposure
  metadata before sealing.

## Evaluation estimand

For each model, budget and observed outing, average the fixed a2 loss
over the policies chosen for all subsets of that budget.
Divide this mean by the loss of the intact-window policy chosen on all
five calibration outings, evaluated on the same sequences of that outing, then
subtract one. Report the five paired outing contrasts, their equal-outing
mean and range, and sensitivity to leaving out each observed outing.
Predeclare the inherited practical target of at most 2% excess loss.
A lower-budget efficiency signal requires an eligible learned arm to
meet this target while intact empirical windows at that same budget
exceed it. Check complete matched support and nominal pass status before
interpreting the contrast. With five independent outings the planned
comparison is descriptive. Overlapping calibration subsets contribute
within-outing variation and do not increase the number of independent
evaluation units.

## Owner execution

1. Use the reviewed branch from the canonical MPR checkout and the
   owner packet's `prepare` action. It verifies the immutable lock,
   accepted model qualification and development inputs. The plan reads
   only the allowlisted development covariate members of the numeric
   archives. It prints the scope statement and plan digest.
2. After independent review, exact-head CI and merge, sync the canonical
   main checkout. Approve the prepared digest for `select` when the
   printed statement accurately describes the team's use of prior
   outcomes. The run claims this frozen comparison once and loads the
   residual arrays of the five calibration donors. Each fit receives
   only the subset's declared labels. Keep the directory and ledger
   if a run is interrupted.
3. Return `successor_budget_choices.private.json` or its digest and the
   arm availability summary. A seal with unavailable selector trials
   preserves coverage and reasons for review. The later custody workflow
   verifies this seal and the eligibility roster, and enforces the
   successor reservation against development export and registry import,
   before opening observed outcomes.

The launcher records fitting, flow refinement, sampling and catalogue
scoring work. The native planner also verifies the selected and prefix
policies. The fit and selection stage contains no observed archive
consumer. Preserve the original rate and joint benchmarks and the
two-arm budget receipt as separate evidence.
