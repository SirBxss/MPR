# Matched development qualification for frozen-cap AR and two-state AIOHMM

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

Both new fits use the reviewed conditioning, regularization and
training-only restart rule of the legacy recipes. Each fold and arm has
three fixed starts with the original seed stride. Select the greatest
training joint log probability and preserve all restart diagnostics. The
limit is 30 EM iterations per start, so the complete plan contains 42
starts. The run reports fit and total qualification times per fold.

Both recipes use the accepted training-fold transform. The v0.15.4
checkpoint itself remains historical. The two new recipes differ in state
structure, convergence and AR bound. A future result comparing these fits
will describe those recipes as a whole. A causal latent-switching or cap
effect would require a controlled comparison.

## Prepare and approve

Use the reviewed source checkout and the existing owner data checkout. The
preparer verifies the original Gaussian lineage and the accepted Flow return
that supplies the frozen states and exact seven folds. It binds the existing
six baseline model hashes, the exact training adapter layout, the two
consumed final roles, the fit recipe, and the current source identity. The
plan has no fitted state.

The CLI has two commands.

- `python -m lane_residuals.cli.matched_ar_variants prepare` takes the
  reviewed tree and runtime digest, both checkout paths, the accepted Flow
  experiment and result pins, and a fresh private output directory.
- `python -m lane_residuals.cli.matched_ar_variants train` takes the same
  arguments and `--approve-plan-sha256` for the printed plan digest. Use
  it after exact-head CI and independent review. This explicitly approves
  this development-only fit plan and records the existing consumption
  and exclusion of the original final outcomes. Use the earlier
  authorizations only as historical evidence for their original fits.

The owner package supplies the exact inputs and commands. The CLI's
`--help` lists positional phases and options. The workflow revalidates the
plan before claiming a fit and makes one attempt per fixed design. Preserve
the claim, authorization and any partial result if a run is interrupted.

## Qualification and evidence

For each retained fit, the probe generates 32 predictions using the original
development validation conditions and sequence offsets. The sampler
receives only those features and offsets, and generates its own residual
history. Save the selected model, reload it through the closed schema and
verify exact free-running draw parity for the same seed. A fold qualifies
when the selected fit converged and the serialized state produces the same
finite physical draws. A nonconverged fit or failed sampler remains visible
with its original evidence. Bound contacts, occupancy and restart
sensitivity are diagnostics.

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
