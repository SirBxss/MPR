# Matched development qualification for frozen-cap AR and two-state AIOHMM

Workflow and owner instructions updated 25 December 2026 for PR #77.

## Owner run status — 26 December 2026

PR #77 merged and the owner completed the sealed development fit. The
private experiment register records the verified admission and fit
diagnostics for both variants. Reuse that result to populate the full
model roster. Preserve the completed attempt and its original inputs.

## Question and scope

Can the two historical recipes produce valid, free-running H100 residual
samplers with the same development splits and training transforms as the
accepted matched family? This study fits the two missing variants and records
their numerical readiness for the planner. The subsequent matched planner
comparison uses the accepted six arms, the newly qualified variants and the
applicable empirical and fixed-policy baselines.

The locked development dataset has seven outing-level folds. Each fit uses
the other six development outings and the exact accepted conditional
Gaussian transform for that fold. Sequences preserve complete 0–100 m
profiles, the six existing features, source clocks and native resets. The
target is the signed SENSOR EDP minus RLMB pseudo-residual in metres. The two
original final outings were scored in PR #75. Their recordings and linked
sessions are outside the frozen development dataset. Keep the original
cohort lock and catalogue at their recorded paths. See the
[experiment register](mpr_experiment_register.md#eligibility-for-a-new-independent-evaluation).

## Fixed fit recipes

| Arm | State structure | AR cap | Covariance regularization | Convergence |
| --- | --- | ---: | --- | --- |
| Frozen-cap AR | One state and a condition-dependent mean | 0.99 | Legacy diagonal shrinkage 0.15 and eigenvalue floor 1e-5 | Relative total training log probability, tolerance 1e-4 |
| Corrected two-state AIOHMM | Two states with input-dependent transitions and state-specific emissions | 0.98 | Same legacy covariance recipe, with shared state pooling | Absolute training log-probability improvement per frame, tolerance 1e-3 |
| Accepted matched one-state AR | Previously fitted reference | 0.99 | Zero diagonal shrinkage and floor 1e-6 | Original v0.19.18 protocol |

Each fold and arm retains three fixed starts with the original seed
stride and the historical conditioning and regularization for that arm.
Select the greatest training joint log probability and preserve all
restart diagnostics. The limit is 30 EM iterations per start, so the plan
contains 42 starts in one claimed run. The report records fit and total
qualification time for each fold and recipe.

Frozen-cap AR is the historical covariance variant of the accepted
one-state AR. Both have cap 0.99. Given the same fold and transform, their
reset means, conditional emission means and AR coefficients correspond.
Their reset and innovation covariance estimates differ through shrinkage
and the eigenvalue floor. The single-state seeds produce the same fit
because every row is assigned to the sole state. The three historical
starts check repeatability for this variant. When both floors are
inactive, 0.15 diagonal shrinkage preserves marginal variances and scales
the off-diagonal entries by 0.85. It can change the spatial roughness of
sampled paths and thereby affect a curvature-sensitive planner.

The two-state arm differs in state structure, convergence and AR bound
from frozen-cap AR. It also differs in covariance regularization from the
accepted one-state fit. A comparison measures differences between whole
recipes. Isolating a switching effect would require its own controlled
study if that claim becomes necessary for the thesis.

## Prepare and approve

Use the reviewed source checkout and the existing owner data checkout. The
preparer verifies the original Gaussian lineage and the accepted Flow return
that supplies the frozen states and exact seven folds. It binds the existing
six baseline model hashes, the exact training adapter layout, the two
consumed final roles, the fit recipe, and the current source identity. The
plan has no fitted state.

The owner runner uses these CLI phases.

- `python -m lane_residuals.cli.matched_ar_variants prepare` takes the
  reviewed tree and runtime digest, both checkout paths, the accepted Flow
  experiment and result pins, and a fresh private output directory. It
  prints the sealed owner statement, planner eligibility rule and plan digest.
- `python -m lane_residuals.cli.matched_ar_variants review --output DIR`
  displays the same statement, rule and digest from the saved plan. The
  runner invokes this phase immediately before asking for approval.
- `python -m lane_residuals.cli.matched_ar_variants train` takes the same
  arguments and `--approve-plan-sha256` for the printed plan digest. Use
  it after exact-head CI, independent review and merge. Approve only if
  the owner statement accurately describes the team's use of prior outcomes.
  The authorization copies the exact text that the owner reviewed.

> The two original final-test outings were scored in PR #75. Their recordings,
> residuals and results were excluded from fitting, configuring and selecting
> these two recipes.

The code validates roster exclusion. The owner statement covers the team's
scientific decisions. Prepare a fresh plan for the correction. Preserve any
earlier plan and authorization as evidence for their original source.

The owner package supplies the exact inputs and commands. The CLI's
`--help` lists positional phases and options. The workflow revalidates the
plan before claiming a fit and makes one attempt per fixed design. The
approval correction retains the original identity of the fit design in the
project attempt ledger. An interruption after the claim writes
`fit_failure_after_claim.private.json` with the active stage and completed
fold results. Preserve it together with the claim, authorization, files and
any partial archive. Keep the process running once a fit is claimed.

## Qualification and evidence

For each retained fit, the probe generates 32 predictions using the original
development validation conditions and sequence offsets. The sampler
receives only those features and offsets, and generates its own residual
history. Save the selected model, reload it through the closed schema and
verify exact free-running draw parity for the same seed. A fold qualifies
when the selected fit converged and the serialized state produces the same
finite physical draws. Frozen-cap AR must also reproduce the accepted
one-state model's standardized reset, emission and AR coefficients to
`rtol=1e-8`, `atol=1e-10`. Each selected fit reports the iteration count,
rejected EM updates and the first warning. Keep nonconverged fits and
sampler failures in the fold results. Bound contacts and occupancy remain
diagnostics.

**Planner eligibility.** Each variant needs all seven folds qualified and
all starts to complete without fit errors, following those two historical
v0.15.3 and v0.15.4 criteria. The selected fit must converge. A nonselected
start that returned a finite state with a convergence warning remains a
completed start and its warning is retained. The receipt reports qualifying
folds, failed starts with available restart records and folds without a
restart table. An ineligible variant keeps its row and reason in the matched
roster with an unavailable planner score. A changed recipe requires a
separate prospective protocol before any planner result for it. The
owner receipt supplies the admission outcome for this specific recipe
and development panel. Each calibration budget needs its own readiness
check.

The private result contains the approved plan, authorization, attempt
claim, native fit reports, state hashes, probe hashes and qualification
status for every fold and arm. Its ZIP has a member checksum list. The probe
establishes numerical sampler readiness. Observed losses, model comparisons,
planner weight choices and independent generalization are evaluated in later
studies. Use the actual qualification results to plan the full-roster
matched development comparison and preserve the original Stage 1 and Stage 2
receipts for parity checks.

Before any new independent observed evaluation, use the separate cohort
and registry amendment. The current strict replay loader pins the original
registry chain and checks all current catalogue events. Keep that catalogue
available for replay until the amendment supports later events.
