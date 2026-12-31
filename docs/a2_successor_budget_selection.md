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
  the distinction from bitwise sample equality. `prepare` requires both
  historical arms to have sampled and selected successfully in every
  archived subset, with the digests, candidate indices and loss vectors
  needed for replay. This check precedes the training claim and label access.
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
  subset, model state and diagnostic evidence where available. A Flow fit,
  refinement or sampling timeout makes that arm unavailable for its
  subset. The remaining arms and subsets continue. Failed historical
  baseline parity stops the study because it invalidates a prerequisite.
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
The primary descriptive comparison is one-state AR and intact empirical
windows at the one-outing budget. This carries forward the learned
selector in the original two-arm design and asks about the largest
predeclared reduction in calibration data. A primary signal requires its
equal-outing mean to meet the target while the same-budget intact windows
mean exceeds it. All five outings must have the complete matched subsets,
the five-outing reference and passing nominal checks for these policies.
An unavailable primary contrast stays unavailable.

Report all budgets and the full roster together, including unavailable
rows. The unconditional and conditional Gaussians, stationary and
frozen-cap AR, and unconditional and conditional Flow Matching are
secondary learned comparisons. Three- and five-outing results for
one-state AR are also secondary. The diagonal Gaussian is a covariance
ablation. Report it with the ordering controls, zero disturbance, the
empirical baselines and fixed controller. No secondary result replaces
the primary comparison. With five independent outings the comparison
is descriptive. Overlapping calibration subsets contribute within-outing
variation and do not increase the number of independent evaluation units.

## Owner execution

1. After independent review, exact-head CI and merge, sync `main` in the
   canonical MPR checkout. Run `prepare` from the current owner packet.
   It verifies the immutable lock, accepted model qualification and
   development inputs. The numeric archive reads are confined to
   allowlisted development covariates. Keep the new plan digest and
   preserve any earlier plan in its original directory.
2. Run `select` with the prepared digest when the printed statement
   accurately describes the team's use of previous and successor
   outcomes. Approval acknowledges the completed comparison on the
   original two outings and fixes the successor reporting plan. The run
   claims the study once and loads the residual arrays of the five
   calibration donors. Each fit receives only its subset's declared
   labels. There are 32 Flow fits and their solver screens. Keep the
   machine awake until they finish.
3. If interrupted after the claim, preserve the directory, ledger and
   diagnostics. This workflow has no resume. Another real attempt needs
   its own reviewed revision that records both attempts.
4. Return `successor_budget_choices.private.json` or its digest and the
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

PR #82 merged and the owner sealed all 16 subsets with zero unavailable
selector trials. Use the [successor observed comparison](a2_successor_observed.md)
for the next phase and keep this training attempt in place.
