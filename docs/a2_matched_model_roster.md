# Matched development planner comparison

## Question and scope

How much does the residual law used for tuning affect the selected
controller and its loss on a common disturbance distribution? This
development comparison uses the original Stage 2 training fold, scenario
clocks, objective and nominal gates. The six training outings provide
both the fitted-state inputs and donors for simulated residuals. The
common evaluation uses fresh Monte Carlo draws from those same donors.
Physical-outing generalization and calibration-data efficiency require
separate experiments.

## Model and policy coverage

| Group | Arms and controls |
| --- | --- |
| Historical Stage 2 replay and matched selection | Zero disturbance, frame empirical, intact empirical windows, unconditional Gaussian, conditional Gaussian, stationary AR, one-state AR, unconditional Flow Matching, conditional Flow Matching |
| Additional roster arms and controls | Diagonal version of the accepted unconditional Gaussian, frozen-cap AR, stationary and one-state AR with permuted draws, matched frozen-cap AR with within-sequence frame shuffling, shuffled empirical windows |
| Fixed policy | Original a2 reference controller, scored on the same common bank with its nominal checks recorded |
| Readiness rows | Two-state and historical three-state AIOHMM. See the private experiment register for the matched readiness record |

The diagonal Gaussian preserves the accepted unconditional mean and
station-wise variances. Frozen-cap uses the PR #77 fold's native
state and the exact accepted training transform. For the stationary AR,
one-state AR and empirical-window controls, permute whole residual
profiles between draws at each noninitial frame. Permute the two draw
halves separately to preserve each frame's sampled distribution at
both 32 and 64 draws. A permutation can leave individual profiles in
place. The frozen-cap ordering control instead permutes
frames within each sequence and draw, including its initial frame. It
preserves each sequence's profile multiset and average profile, and may
change which profile occurs at a given context frame. Window-level
offsets can survive this ordering control. The old single-outing frozen
checkpoint, cap sensitivities and synthetic Flow prototypes retain their
historical records.

## Select, freeze and evaluate

1. Verify the accepted effort grid, original development identities,
   Stage 2 receipts and archived PR #77 qualification. Reproduce the
   exact original selection draw digests. Recompute the Stage 1 rate
   landscape and recover its choices from the Stage 2 slice receipt.
   Verify the original Stage 2 selected policies and training losses.
2. Freeze one nominal-feasible catalogue from the Stage 2 weight box
   and the same mesh, boundary refinement and Sobol design already
   used by the matched-budget benchmark. This catalogue uses nominal
   metadata only. Select each eligible sampler using 64 draws and
   report the 32-draw sensitivity. Validate selected policies with
   the original native nominal rollout. A shared bounded catalogue
   gives each sampler the same choices and measures performance within
   that catalogue. The earlier continuous landscapes stay as references.
3. After the choices are sealed, reproduce the saved Stage 2 independent
   scores, including the Stage 1 policy baselines. Generate the common
   evaluation bank with seed 193407. Score every frozen policy on the
   same intact empirical windows. Report normalized tracking,
   acceleration and jerk components, total loss, paired differences
   versus the intact-window-selected policy, paired Monte Carlo standard
   errors and the inherited descriptive 2% band. Eligible arms may
   choose the same policy. Keep all readiness rows with their reasons.

The replay pins the solver and numeric dependencies. A Python patch
release within the same major and minor version can be used if the
original draw hashes and independent scores reproduce. Record both
runtime identities. Keep the approved cohort and catalogue available
throughout selection and evaluation. Use a fresh private output
directory and preserve failures and original receipts.

## Completed development comparison

PR #78 merged with the completed comparison. It reran the Stage 1 rate
search and re-scored the frozen Stage 2 policies. It also reproduced
their saved independent simulation scores. Its private experiment
register contains the choices, scores, qualification outcomes and
producing source identity.

The intact-window selector uses the scoring law and the same donor pool
as the common bank. Interpret the size of each paired difference against
the descriptive 2% band. The paired Monte Carlo standard error measures
draw variability on this fixed development panel. A different policy
can tie with or improve on the intact-window choice in a finite draw
bank. Independent-outing performance requires separate evaluation.
Shared choices on a finite catalogue can arise at active nominal
gates or box edges. Check the selected policy's constraint slack and
the number of near-best catalogue entries when interpreting agreement.

## Workflow regression and qualification evidence

The workflow test selects on a synthetic development panel, seals the
choices, refuses a mismatched seal before sampling, and scores the
entire eligible roster and fixed control on a new common bank.

Each archived fold requires its qualification receipt. Completed folds
bind both the fit and model files. A fit failure has neither file.
A sampler failure retains the fit file and binds the model file if
serialization completed. A coefficient-parity failure retains both.
The loader checks those contracts, verifies each recorded digest and
recomputes each arm's admission. The original benchmark still requires
the accepted frozen-cap state. Keep every failure and its reason in
the private qualification archive.

## Next study

The next data-efficiency study needs budget-specific fits for each
eligible law and observed evaluation on fresh independent outings.
Measure whether a method at a lower budget reaches the full-budget
intact-window reference within a predeclared margin while intact
windows at that same lower budget miss it. Transfer across scenarios
or perception versions needs its own prospectively defined test.
